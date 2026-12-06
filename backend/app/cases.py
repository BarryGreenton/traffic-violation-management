from decimal import Decimal

from .common import audit, found, notify_owner, number, require
from .db import now
from .integrations import enqueue

ACTIVE_APPEALS = ("pending", "reviewing", "supplement")

VIOLATION_SELECT = """
    SELECT v.*,i.road,i.road_position,i.region,i.longitude,i.latitude,i.description,i.source,i.device_id,
           vc.plate_no,vc.plate_color,vc.vehicle_type,t.code AS violation_code,
           d.id AS decision_id,d.decision_no,d.decided_at,
           a.id AS appeal_id,a.status AS appeal_status,
           p.id AS payment_id,p.status AS payment_status,p.receipt_no,
           CASE
               WHEN a.status IN ('pending','reviewing','supplement') THEN 'appealing'
               WHEN v.status='revoked' THEN 'appeal_accepted'
               WHEN a.status='partial' THEN 'appeal_partial'
               WHEN a.status='rejected' THEN 'appeal_rejected'
               WHEN p.status='paid' THEN 'paid'
               WHEN d.id IS NOT NULL THEN 'awaiting_payment'
               ELSE 'unprocessed'
           END AS display_status
    FROM violations v
    JOIN violation_intakes i ON i.id=v.intake_id
    JOIN violation_types t ON t.id=v.type_id
    LEFT JOIN vehicles vc ON vc.id=v.vehicle_id
    LEFT JOIN decisions d ON d.violation_id=v.id
    LEFT JOIN appeals a ON a.id=(SELECT MAX(aa.id) FROM appeals aa WHERE aa.violation_id=v.id)
    LEFT JOIN payments p ON p.id=(SELECT MAX(pp.id) FROM payments pp WHERE pp.decision_id=d.id)
"""


def owner_scope():
    return """((v.liable_owner_id=%s AND v.vehicle_id IS NULL) OR EXISTS (
        SELECT 1 FROM vehicle_bindings b WHERE b.vehicle_id=v.vehicle_id AND b.owner_id=%s
    ))"""


def owner_case(db, violation_id, owner_id, *, locked=False):
    if locked:
        found(db.one("SELECT id FROM violations WHERE id=%s FOR UPDATE", (violation_id,)))
    return found(db.one(
        VIOLATION_SELECT + f" WHERE v.id=%s AND {owner_scope()}",
        (violation_id, owner_id, owner_id),
    ))


def officer_jurisdiction(db, actor_id):
    return found(db.one(
        """SELECT o.*,d.region,d.parent_id,d.name AS department_name
           FROM officers o JOIN departments d ON d.id=o.department_id WHERE o.account_id=%s""",
        (actor_id,),
    ))


def assignable_intake(db, intake):
    return db.one(
        """SELECT o.account_id FROM owners o
           JOIN vehicles vc ON vc.id=%s AND vc.registered_owner_identity=o.identity_no
           UNION SELECT account_id FROM owners WHERE identity_no=%s
           LIMIT 1""",
        (intake["vehicle_id"], intake["subject_identity"]),
    )


def new_violation(db, intake, actor):
    kind = found(db.one(
        """SELECT t.name,t.procedure_kind,a.article_no,a.content,a.active AS article_active,l.law_no,l.title
           FROM violation_types t JOIN law_articles a ON t.article_id=a.id
           JOIN laws l ON l.id=a.law_id WHERE t.id=%s""",
        (intake["type_id"],),
    ))
    require(kind["article_active"], "处罚依据已废止，请先修正违章类型或退回记录", 409)
    liable = assignable_intake(db, intake)
    from datetime import timedelta
    violation_no = number("V")
    violation_id = db.insert("violations", {
        "violation_no": violation_no, "intake_id": intake["id"], "vehicle_id": intake["vehicle_id"],
        "liable_owner_id": liable["account_id"] if liable else None,
        "type_id": intake["type_id"], "occurred_at": intake["occurred_at"],
        "due_on": now().date() + timedelta(days=30),
        "type_name": kind["name"],
        "law_snapshot": f"{kind['title']}（{kind['law_no']}）{kind['article_no']} {kind['content']}",
        "procedure_kind": kind["procedure_kind"], "original_fine": intake["fine"], "original_points": intake["points"],
        "fine": intake["fine"], "points": intake["points"],
    })
    db.update("violation_intakes", {"status": "approved"}, "id", intake["id"])
    recipients = db.all("SELECT owner_id FROM vehicle_bindings WHERE vehicle_id=%s", (intake["vehicle_id"],))
    if not intake["vehicle_id"] and liable:
        recipients = [{"owner_id": liable["account_id"]}]
    for row in recipients:
        notify_owner(db, row["owner_id"], f"violation:{violation_id}", "新增违章", f"{violation_no} 已审核通过。")
    audit(db, actor, "violation_publish", violation_id)
    return violation_id, violation_no


def decision(db, case, actor, channel, signature, existing_no=None):
    require(case["status"] == "unprocessed" and not case["decision_id"], "该违章已处理或撤销", 409)
    require(case["appeal_status"] not in ACTIVE_APPEALS, "申诉处理中，暂不能确认处罚", 409)
    require(bool(signature.strip()), "请填写处罚决定书签名", 422)
    decision_no = existing_no or number("D")
    decision_id = db.insert("decisions", {
        "decision_no": decision_no, "violation_id": case["id"], "operator_id": actor, "channel": channel,
        "signature": signature.strip(), "fine_snapshot": case["fine"], "points_snapshot": case["points"],
    })
    db.update("violations", {"status": "processed"}, "id", case["id"])
    if case["points"] and case["liable_owner_id"]:
        add_points(db, case["liable_owner_id"], case["id"], case["points"], "decision", f"decision:{decision_id}")
    audit(db, actor, "decision_issue", decision_id, details={"channel": channel})
    return {"decision_id": decision_id, "decision_no": decision_no, "fine": case["fine"]}


def add_points(db, owner, violation, delta, reason, event_key):
    db.insert("point_entries", {
        "owner_id": owner, "violation_id": violation, "delta": delta, "reason": reason, "event_key": event_key,
    })


def points_in_cycle(db, owner_id):
    row = db.one(
        """SELECT o.points_opening+COALESCE(SUM(p.delta),0) AS point_total
           FROM owners o LEFT JOIN point_entries p ON p.owner_id=o.account_id
             AND (o.cycle_start IS NULL OR p.created_at>=o.cycle_start)
           WHERE o.account_id=%s GROUP BY o.account_id,o.points_opening""",
        (owner_id,),
    )
    return max(0, int(row["point_total"])) if row else 0


def queue_refund(db, case, appeal_id, target_fine, full_refund):
    payment = db.one(
        "SELECT * FROM payments WHERE decision_id=%s AND status='paid' ORDER BY id DESC LIMIT 1",
        (case["decision_id"],),
    )
    if not payment:
        return None
    committed = db.one("SELECT COALESCE(SUM(amount),0) AS amount FROM refunds WHERE payment_id=%s", (payment["id"],))
    target_total = Decimal("0") if full_refund else target_fine + min(target_fine, payment["late_fee"])
    amount = payment["amount"] - committed["amount"] - target_total
    if amount <= 0:
        return None
    refund_no = number("R")
    refund_id = db.insert("refunds", {
        "refund_no": refund_no, "payment_id": payment["id"], "appeal_id": appeal_id, "amount": amount,
    })
    enqueue(db, f"refund:{refund_no}", "bank", "refund", {
        "refund_id": refund_id, "refund_no": refund_no, "amount": str(amount),
        "payment_reference": payment["provider_ref"],
    })
    return refund_no
