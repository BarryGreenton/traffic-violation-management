import asyncio
import logging
import os
from datetime import timedelta

import httpx

from .common import decode, notify_owner
from .db import as_json, now, transaction

logger = logging.getLogger(__name__)


def mode():
    return os.getenv("INTEGRATION_MODE", "mock")


def call(provider, operation, payload, event_key=None):
    if mode() == "mock":
        return simulate(provider, operation, payload)
    if mode() != "http":
        raise ValueError("unknown integration mode")
    base = os.getenv("INTEGRATION_BASE_URL", "").rstrip("/")
    token = os.getenv("INTEGRATION_TOKEN", "")
    if not base.startswith("https://") or not token:
        raise RuntimeError("HTTPS gateway and gateway token required")
    headers = {"Authorization": f"Bearer {token}"}
    if event_key:
        headers["Idempotency-Key"] = event_key
    response = httpx.post(f"{base}/{provider}/{operation}", json=payload, headers=headers, timeout=8)
    response.raise_for_status()
    result = response.json()
    if not isinstance(result, dict):
        raise ValueError("invalid gateway response")
    return result


def simulate(provider, operation, payload):
    if (provider, operation) == ("dmv", "check_vehicle"):
        return {"verified": bool(payload["demo_verified"])}
    if (provider, operation) == ("dmv", "lookup_vehicle"):
        return {"vehicle": None}
    if (provider, operation) == ("dmv", "learning"):
        if payload["identity_no"] != "DEMO-OWNER-001":
            return {"records": []}
        return {"records": [{
            "course_code": "DEMO-VOL",
            "studied_on": (now().date() - timedelta(days=1)).isoformat(),
            "minutes": 25, "exam_score": 92, "completed": True, "external_key": "DEMO-DMV-SYNC-01",
        }]}
    if (provider, operation) == ("bank", "charge"):
        return {"paid": True, "reference": "BANK-" + payload["order_no"]}
    if (provider, operation) == ("treasury", "receipt"):
        return {"receipt_no": "FISCAL-" + payload["order_no"]}
    if (provider, operation) == ("bank", "refund"):
        return {"refunded": True, "reference": "RETURN-" + payload["refund_no"]}
    if (provider, operation) == ("court", "case_status"):
        return payload.get("demo_state") or {"status": "no_case", "reference": None}
    if (provider, operation) == ("court", "refer_case"):
        return {"reference": "COURT-" + payload["violation_no"], "status": "received"}
    if (provider, operation) == ("messaging", "deliver"):
        return {"accepted": True}
    if (provider, operation) == ("monitor", "recognize_plate"):
        return {"plate_no": payload.get("demo_plate_hint"), "plate_color": payload.get("demo_color_hint")}
    raise ValueError("unsupported simulated operation")


def enqueue(db, key, provider, operation, payload):
    db.execute(
        """INSERT IGNORE INTO integration_events (event_key,provider,operation,payload)
           VALUES (%s,%s,%s,%s)""",
        (key, provider, operation, as_json(payload)),
    )


def queue_notifications(db):
    rows = db.all(
        """SELECT n.*,o.phone,o.email FROM notifications n LEFT JOIN owners o ON o.account_id=n.recipient_id
           WHERE n.status='queued' AND NOT EXISTS (
               SELECT 1 FROM integration_events e WHERE e.event_key=CONCAT('notification:',n.id)
           ) ORDER BY n.id LIMIT 100""",
    )
    for row in rows:
        enqueue(db, f"notification:{row['id']}", "messaging", "deliver", {
            "notification_id": row["id"],
            "recipient_id": row["recipient_id"],
            "recipient": {"app": row["recipient_id"], "email": row["email"], "sms": row["phone"]}[row["channel"]],
            "channel": row["channel"], "title": row["title"], "body": row["body"],
        })


def queue_announcements(db):
    # 批量扇出单独执行，涵盖预约发布和此前未绑定目标车辆的用户。
    db.execute(
        """INSERT IGNORE INTO notifications (recipient_id,source_key,title,body,channel,status)
           SELECT a.id,CONCAT('announcement:', n.id),n.title,n.body,c.channel,
                  IF(c.channel='inbox','sent','queued')
           FROM announcements n JOIN accounts a ON a.active=1
           LEFT JOIN owners o ON o.account_id=a.id
           CROSS JOIN (SELECT 'inbox' channel UNION ALL SELECT 'sms' UNION ALL SELECT 'app' UNION ALL SELECT 'email') c
           WHERE n.publish_at<=NOW() AND n.visible_from<=NOW() AND n.expires_at>NOW()
             AND (n.region IS NULL OR o.address LIKE CONCAT('%%',n.region,'%%'))
             AND (n.vehicle_type IS NULL OR EXISTS (
                   SELECT 1 FROM vehicle_bindings b JOIN vehicles v ON v.id=b.vehicle_id
                   WHERE b.owner_id=a.id AND v.vehicle_type=n.vehicle_type))
             AND (c.channel='inbox' OR (c.channel='sms' AND o.notify_sms=1)
                  OR (c.channel='app' AND o.notify_app=1) OR (c.channel='email' AND o.notify_email=1))
             AND NOT EXISTS (SELECT 1 FROM notifications sent WHERE sent.recipient_id=a.id
                   AND sent.source_key=CONCAT('announcement:',n.id) AND sent.channel=c.channel)
           LIMIT 5000""",
    )


def finalize(db, event, payload, result):
    provider, operation = event["provider"], event["operation"]
    if (provider, operation) == ("bank", "charge"):
        payment = db.one("SELECT * FROM payments WHERE id=%s FOR UPDATE", (payload["payment_id"],))
        if result.get("paid") is True and result.get("reference"):
            db.update("payments", {
                "status": "paid", "provider_ref": result["reference"], "paid_at": now(),
            }, "id", payment["id"])
            enqueue(db, f"receipt:{payment['order_no']}", "treasury", "receipt", {
                "payment_id": payment["id"], "order_no": payment["order_no"], "amount": str(payment["amount"]),
                "bank_reference": result["reference"],
            })
            notify_owner(db, payment["payer_id"], f"paid:{payment['id']}", "缴费成功", f"支付单 {payment['order_no']} 已确认。")
        elif result.get("paid") is False and result.get("final") is True:
            db.update("payments", {"status": "failed"}, "id", payment["id"])
        else:
            raise ValueError("payment confirmation pending")
    elif (provider, operation) == ("treasury", "receipt"):
        if not result.get("receipt_no"):
            raise ValueError("missing fiscal receipt number")
        db.update("payments", {"receipt_no": result["receipt_no"]}, "id", payload["payment_id"])
    elif (provider, operation) == ("bank", "refund"):
        if result.get("refunded") is not True or not result.get("reference"):
            raise ValueError("refund confirmation pending")
        db.update("refunds", {
            "status": "refunded", "provider_ref": result["reference"], "completed_at": now(),
        }, "id", payload["refund_id"])
    elif provider == "messaging":
        if result.get("accepted") is not True:
            raise ValueError("notification delivery rejected")
        db.update("notifications", {"status": "sent"}, "id", payload["notification_id"])
    elif provider == "court" and not result.get("status"):
        raise ValueError("missing court status")


def process_events(limit=30):
    with transaction() as db:
        queue_announcements(db)
        queue_notifications(db)
    count = 0
    for _ in range(limit):
        with transaction() as db:
            event = db.one(
                """SELECT * FROM integration_events
                   WHERE status='pending' AND (attempts=0 OR updated_at <= NOW() - INTERVAL 5 SECOND)
                   ORDER BY id LIMIT 1 FOR UPDATE SKIP LOCKED""",
            )
            if not event:
                break
            count += 1
            payload = decode(event["payload"])
            db.execute("SAVEPOINT event_delivery")
            try:
                if mode() == "mock" and event["provider"] == "court" and event["operation"] == "case_status":
                    prior = db.one(
                        """SELECT response_body FROM integration_events
                           WHERE provider='court' AND operation='refer_case' AND status='done'
                           AND JSON_UNQUOTE(JSON_EXTRACT(payload,'$.violation_no'))=%s ORDER BY id DESC LIMIT 1""",
                        (payload["violation_no"],),
                    )
                    if prior:
                        payload["demo_state"] = decode(prior["response_body"])
                result = call(event["provider"], event["operation"], payload, event["event_key"])
                finalize(db, event, payload, result)
                db.update("integration_events", {
                    "status": "done", "response_body": as_json(result), "attempts": event["attempts"] + 1,
                    "last_error": None,
                }, "id", event["id"])
            except Exception as error:
                db.execute("ROLLBACK TO SAVEPOINT event_delivery")
                attempts = event["attempts"] + 1
                db.update("integration_events", {
                    "status": "failed" if attempts >= 3 else "pending",
                    "attempts": attempts, "last_error": type(error).__name__,
                }, "id", event["id"])
    return count


async def worker():
    while True:
        try:
            await asyncio.to_thread(process_events)
        except Exception:
            logger.exception("Integration queue could not run")
        await asyncio.sleep(3)
