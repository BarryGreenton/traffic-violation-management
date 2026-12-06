from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

import httpx
from fastapi import APIRouter, Query, Request
from pydantic import Field

from .auth import Db, role
from .cases import ACTIVE_APPEALS, VIOLATION_SELECT, decision, owner_case, owner_scope, points_in_cycle
from .common import Input, audit, found, number, plate, require
from .db import now
from .files import pdf
from .integrations import call, enqueue, mode
from .uploads import attach

router = APIRouter(prefix="/api/owner", tags=["车主"])
Owner = Annotated[dict, role("owner", permission="owner.service")]
METHODS = Literal["bank_card", "alipay", "wechat", "unionpay"]
APPEAL_TYPES = Literal["cloned_plate", "unclear_image", "signal_fault", "emergency_vehicle", "emergency", "payment_not_updated", "other"]


class Profile(Input):
    phone: str | None = Field(None, max_length=30)
    email: str | None = Field(None, max_length=160, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    address: str | None = Field(None, max_length=250)
    notify_sms: bool | None = None
    notify_app: bool | None = None
    notify_email: bool | None = None


class VehicleBinding(Input):
    plate_no: str = Field(max_length=20)
    plate_color: str = Field(max_length=20)
    vehicle_type: str | None = Field(default=None, max_length=30)
    vin: str = Field(min_length=17, max_length=17, pattern=r"^[A-HJ-NPR-Za-hj-npr-z0-9]{17}$")
    engine_no: str | None = Field(default=None, max_length=40)
    model: str | None = Field(default=None, max_length=80)
    color: str | None = Field(default=None, max_length=25)
    registered_on: date | None = None
    usage_type: str | None = Field(default=None, max_length=30)
    registered_owner_name: str = Field(max_length=80)
    registered_owner_identity: str = Field(max_length=32)


class Sign(Input):
    signature: str = Field(max_length=150)


class Pay(Input):
    method: METHODS


class AppealInput(Input):
    kind: APPEAL_TYPES
    reason: str = Field(min_length=3, max_length=4000)
    upload_ids: list[int] = Field(min_length=1, max_length=12)


class Supplement(Input):
    notes: str = Field(max_length=4000)
    upload_ids: list[int] = Field(min_length=1, max_length=12)


@router.get("/profile")
def get_profile(db: Db, actor: Owner):
    owner = found(db.one("SELECT * FROM owners WHERE account_id=%s", (actor["id"],)))
    owner["points"] = points_in_cycle(db, actor["id"])
    return owner


@router.patch("/profile")
def patch_profile(data: Profile, db: Db, actor: Owner):
    values = data.model_dump(exclude_unset=True)
    for key, value in values.items():
        require(not key.startswith("notify_") or value is not None, "通知开关不能为空", 422)
    db.update("owners", values, "account_id", actor["id"])
    audit(db, actor["id"], "owner_profile_edit")
    return get_profile(db, actor)


@router.get("/vehicles")
def vehicles(db: Db, actor: Owner):
    return db.all(
        """SELECT v.*,b.bound_at FROM vehicle_bindings b JOIN vehicles v ON b.vehicle_id=v.id
           WHERE b.owner_id=%s ORDER BY b.bound_at DESC,v.id""",
        (actor["id"],),
    )


@router.post("/vehicles")
def bind(data: VehicleBinding, db: Db, actor: Owner):
    owner = found(db.one("SELECT * FROM owners WHERE account_id=%s FOR UPDATE", (actor["id"],)))
    cleaned_plate, vin = plate(data.plate_no), data.vin.upper()
    require(owner["identity_no"] == data.registered_owner_identity and owner["full_name"] == data.registered_owner_name,
            "行驶证姓名和证件号码须与车主账号一致")
    vehicle = db.one(
        "SELECT * FROM vehicles WHERE plate_no=%s AND plate_color=%s FOR UPDATE", (cleaned_plate, data.plate_color),
    )
    if not vehicle and mode() == "http":
        try:
            result = call("dmv", "lookup_vehicle", {"plate_no": cleaned_plate, "plate_color": data.plate_color})
        except (httpx.HTTPError, ValueError, RuntimeError):
            require(False, "车管所服务暂不可用", 502)
        official = result.get("vehicle")
        if official:
            fields = VehicleBinding.model_validate(official).model_dump()
            require(fields["usage_type"] and fields["vehicle_type"], "车管所返回的车辆信息不完整", 502)
            vehicle_id = db.insert("vehicles", fields)
            vehicle = found(db.one("SELECT * FROM vehicles WHERE id=%s", (vehicle_id,)))
    require(vehicle is not None, "车管所车辆库未查到这辆车")
    matches = vehicle["registered_owner_identity"] == owner["identity_no"] and vehicle["vin"] == vin
    try:
        reply = call("dmv", "check_vehicle", {
            "plate_no": cleaned_plate, "plate_color": data.plate_color, "vin": vin,
            "owner_name": data.registered_owner_name, "identity_no": owner["identity_no"], "demo_verified": matches,
        })
    except (httpx.HTTPError, ValueError, RuntimeError):
        require(False, "车管所服务暂不可用", 502)
    require(matches and reply.get("verified") is True, "车辆 VIN 或车主身份校验失败")
    require(vehicle["usage_type"] == "非营运", "当前车主账号仅支持绑定非营运车辆")
    already = db.one("SELECT 1 FROM vehicle_bindings WHERE owner_id=%s AND vehicle_id=%s", (actor["id"], vehicle["id"]))
    if not already:
        total = db.one("SELECT COUNT(*) AS total FROM vehicle_bindings WHERE owner_id=%s", (actor["id"],))
        require(total["total"] < 5, "一个车主账号最多绑定 5 辆非营运车辆", 409)
        db.insert("vehicle_bindings", {"owner_id": actor["id"], "vehicle_id": vehicle["id"]})
        audit(db, actor["id"], "vehicle_bind", vehicle["id"])
    return {"vehicle_id": vehicle["id"], "verified": True}


@router.delete("/vehicles/{vehicle_id}")
def unbind(vehicle_id: int, db: Db, actor: Owner):
    db.one("SELECT account_id FROM owners WHERE account_id=%s FOR UPDATE", (actor["id"],))
    db.execute("DELETE FROM vehicle_bindings WHERE owner_id=%s AND vehicle_id=%s", (actor["id"], vehicle_id))
    audit(db, actor["id"], "vehicle_unbind", vehicle_id)
    return {"ok": True}


@router.get("/violations")
def violations(db: Db, actor: Owner, plate_no: str = "",
               start: date | None = None, end: date | None = None, status: str = "", decision_no: str = "",
               page: Annotated[int, Query(ge=1, le=10000)] = 1):
    require(not start or not end or start <= end, "日期范围无效", 422)
    conditions = [owner_scope()]
    params = [actor["id"], actor["id"]]
    if plate_no:
        conditions.append("vc.plate_no=%s")
        params.append(plate(plate_no))
    if start:
        conditions.append("v.occurred_at >= %s")
        params.append(start)
    if end:
        conditions.append("v.occurred_at < DATE_ADD(%s, INTERVAL 1 DAY)")
        params.append(end)
    if decision_no:
        conditions.append("d.decision_no=%s")
        params.append(decision_no)
    sql = VIOLATION_SELECT + " WHERE " + " AND ".join(conditions)
    if status:
        sql = f"SELECT * FROM ({sql}) scoped WHERE display_status=%s"
        params.append(status)
        sql += " ORDER BY occurred_at DESC,id DESC"
    else:
        sql += " ORDER BY v.occurred_at DESC,v.id DESC"
    return db.all(sql + " LIMIT 30 OFFSET %s", (*params, (page - 1) * 30))


@router.get("/violations/{violation_id}")
def details(violation_id: int, db: Db, actor: Owner):
    case = owner_case(db, violation_id, actor["id"])
    case["evidence"] = db.all(
        """SELECT u.id,u.original_name,u.mime FROM intake_evidence e JOIN uploads u ON e.upload_id=u.id
           WHERE e.intake_id=%s ORDER BY u.id""",
        (case["intake_id"],),
    )
    return case


def responsible(case, actor):
    require(case["liable_owner_id"] in (None, actor["id"]), "该处罚归属于其他当事人，请在窗口核验", 403)
    return case


@router.post("/violations/{violation_id}/confirm")
def confirm(violation_id: int, data: Sign, db: Db, actor: Owner):
    case = responsible(owner_case(db, violation_id, actor["id"], locked=True), actor)
    require(
        case["procedure_kind"] == "simple" and case["source"] == "monitor" and case["fine"] <= 200 and case["points"] <= 3,
        "该违章需到交警大队窗口处理", 409,
    )
    require(case["due_on"] >= now().date(), "线上处理已逾期，请到交警大队窗口", 409)
    profile = db.one("SELECT full_name FROM owners WHERE account_id=%s", (actor["id"],))
    require(data.signature == profile["full_name"], "请填写与车主实名一致的签名")
    return decision(db, case, actor["id"], "online", data.signature)


def payment_quote(case):
    require(case["decision_id"] and case["status"] == "processed", "请先确认处理且处罚有效", 409)
    days = max(0, (now().date() - case["decided_at"].date()).days - 15)
    late_fee = min(case["fine"], (case["fine"] * Decimal("0.03") * days).quantize(Decimal("0.01")))
    return {"decision_no": case["decision_no"], "fine": case["fine"], "late_fee": late_fee, "amount": case["fine"] + late_fee}


@router.get("/violations/{violation_id}/quote")
def quote(violation_id: int, db: Db, actor: Owner):
    return payment_quote(responsible(owner_case(db, violation_id, actor["id"]), actor))


@router.post("/violations/{violation_id}/pay")
def pay(violation_id: int, data: Pay, db: Db, actor: Owner):
    case = responsible(owner_case(db, violation_id, actor["id"], locked=True), actor)
    require(case["appeal_status"] not in ACTIVE_APPEALS, "请等待申诉结果", 409)
    amounts = payment_quote(case)
    existing = db.one(
        "SELECT id,order_no,status FROM payments WHERE decision_id=%s AND status IN ('paid','pending') ORDER BY id DESC LIMIT 1",
        (case["decision_id"],),
    )
    if existing:
        return existing
    order_no = number("P")
    payment_id = db.insert("payments", {
        "order_no": order_no, "decision_id": case["decision_id"], "payer_id": actor["id"], "method": data.method,
        "fine": amounts["fine"], "late_fee": amounts["late_fee"], "amount": amounts["amount"],
    })
    enqueue(db, f"charge:{order_no}", "bank", "charge", {
        "order_no": order_no, "payment_id": payment_id, "amount": str(amounts["amount"]), "method": data.method,
    })
    audit(db, actor["id"], "payment_create", payment_id)
    return {"id": payment_id, "order_no": order_no, "status": "pending"}


@router.get("/payments")
def payments(db: Db, actor: Owner):
    return db.all(
        """SELECT p.*,d.decision_no,
              (SELECT COALESCE(SUM(r.amount),0) FROM refunds r WHERE r.payment_id=p.id AND r.status='refunded') AS refunded
           FROM payments p JOIN decisions d ON p.decision_id=d.id WHERE p.payer_id=%s ORDER BY p.id DESC LIMIT 100""",
        (actor["id"],),
    )


@router.get("/payments/{payment_id}/receipt")
def receipt(payment_id: int, db: Db, actor: Owner):
    row = found(db.one(
        """SELECT p.*,d.decision_no FROM payments p JOIN decisions d ON d.id=p.decision_id
           WHERE p.id=%s AND p.payer_id=%s AND p.status='paid' AND p.receipt_no IS NOT NULL""",
        (payment_id, actor["id"]),
    ), "财政凭证尚未生成或没有访问权限")
    return pdf("电子缴款凭证", [
        ["课程演示票据"], ["财政票据号码", row["receipt_no"]], ["处罚决定书", row["decision_no"]],
        ["缴款单号", row["order_no"]], ["罚款", row["fine"]], ["滞纳金", row["late_fee"]],
        ["实缴", row["amount"]], ["支付方式", row["method"]], ["缴费时间", row["paid_at"]],
    ], row["order_no"])


@router.get("/violations/{violation_id}/decision")
def decision_file(violation_id: int, request: Request, db: Db, actor: Owner):
    case = responsible(owner_case(db, violation_id, actor["id"]), actor)
    return decision_pdf(db, case, request)


def decision_pdf(db, case, request):
    row = found(db.one("SELECT * FROM decisions WHERE violation_id=%s", (case["id"],)), "处罚决定书尚未生成")
    origin = str(request.base_url).rstrip("/")
    link = f"{origin}/#/pages/index/index?decision={row['decision_no']}"
    return pdf("电子处罚决定书", [
        ["课程演示文书"], ["编号", row["decision_no"]], ["违章编号", case["violation_no"]],
        ["处理方式", row["channel"]], ["签名", row["signature"]], ["处理日期", row["decided_at"]],
        ["处罚金额", row["fine_snapshot"]], ["记分", row["points_snapshot"]], ["当前处罚状态", case["status"]],
        ["处罚依据", case["law_snapshot"]],
    ], row["decision_no"], qr_url=link)


@router.post("/violations/{violation_id}/appeals")
def create_appeal(violation_id: int, data: AppealInput, db: Db, actor: Owner):
    case = responsible(owner_case(db, violation_id, actor["id"], locked=True), actor)
    require(case["status"] != "revoked" and case["appeal_status"] not in ACTIVE_APPEALS, "已有进行中的申诉或原违章已撤销", 409)
    require(case["payment_status"] != "pending", "支付确认中，请稍后再申诉", 409)
    appeal_no = number("A")
    appeal_id = db.insert("appeals", {
        "appeal_no": appeal_no, "violation_id": violation_id, "owner_id": actor["id"],
        "kind": data.kind, "reason": data.reason, "status": "pending",
    })
    attach(db, actor["id"], "appeal_evidence", "appeal_id", appeal_id, data.upload_ids)
    db.insert("appeal_actions", {"appeal_id": appeal_id, "actor_id": actor["id"], "action_code": "submitted", "notes": data.reason})
    audit(db, actor["id"], "appeal_submit", appeal_id)
    return {"id": appeal_id, "appeal_no": appeal_no, "status": "pending"}


def appeal_details(db, appeal):
    appeal["actions"] = db.all(
        "SELECT action_code,notes,created_at FROM appeal_actions WHERE appeal_id=%s ORDER BY id", (appeal["id"],),
    )
    appeal["evidence"] = db.all(
        """SELECT u.id,u.original_name,u.mime FROM appeal_evidence e JOIN uploads u ON u.id=e.upload_id
           WHERE e.appeal_id=%s ORDER BY u.id""", (appeal["id"],),
    )
    appeal["refunds"] = db.all(
        "SELECT refund_no,amount,status,completed_at FROM refunds WHERE appeal_id=%s ORDER BY id", (appeal["id"],),
    )
    return appeal


@router.get("/appeals")
def appeals(db: Db, actor: Owner):
    return db.all(
        """SELECT a.*,v.violation_no FROM appeals a JOIN violations v ON a.violation_id=v.id
           WHERE a.owner_id=%s ORDER BY a.id DESC LIMIT 100""",
        (actor["id"],),
    )


@router.get("/appeals/{appeal_id}")
def view_appeal(appeal_id: int, db: Db, actor: Owner):
    return appeal_details(db, found(db.one("SELECT * FROM appeals WHERE id=%s AND owner_id=%s", (appeal_id, actor["id"]))))


@router.post("/appeals/{appeal_id}/supplement")
def supplement(appeal_id: int, data: Supplement, db: Db, actor: Owner):
    appeal = found(db.one("SELECT * FROM appeals WHERE id=%s AND owner_id=%s FOR UPDATE", (appeal_id, actor["id"])))
    require(appeal["status"] == "supplement", "该申诉当前无需补材料", 409)
    attach(db, actor["id"], "appeal_evidence", "appeal_id", appeal_id, data.upload_ids)
    db.insert("appeal_actions", {
        "appeal_id": appeal_id, "actor_id": actor["id"], "action_code": "supplemented", "notes": data.notes,
    })
    db.update("appeals", {"status": "pending"}, "id", appeal_id)
    audit(db, actor["id"], "appeal_supplement", appeal_id)
    return {"status": "pending"}


@router.get("/learning")
def learning(db: Db, actor: Owner):
    owner = found(db.one("SELECT * FROM owners WHERE account_id=%s", (actor["id"],)))
    rows = db.all(
        """SELECT s.*,c.title,c.kind FROM study_records s JOIN courses c ON c.id=s.course_id
           WHERE s.owner_id=%s ORDER BY s.studied_on DESC,s.id DESC""",
        (actor["id"],),
    )
    current = [row for row in rows if not owner["cycle_start"] or row["studied_on"] >= owner["cycle_start"]]
    points = points_in_cycle(db, actor["id"])
    return {
        "points": points,
        "total_minutes": sum(row["minutes"] for row in rows),
        "full_points_required": points >= 12,
        "review_completed": any(row["kind"] == "review" and row["completed"] for row in current),
        "full_points_completed": any(row["kind"] == "full_points" and row["completed"] and (row["exam_score"] or 0) >= 90 for row in current),
        "message": "需参加为期 7 天的道路交通安全学习并通过科目一考试。" if points >= 12 else "当前记分未达到 12 分。",
        "records": rows,
    }


@router.post("/learning/sync")
def sync_learning(db: Db, actor: Owner):
    owner = found(db.one("SELECT identity_no,license_no FROM owners WHERE account_id=%s", (actor["id"],)))
    try:
        result = call("dmv", "learning", {"identity_no": owner["identity_no"], "license_no": owner["license_no"]})
        require(isinstance(result.get("records"), list), "车管所学习记录格式不正确", 502)
        for item in result["records"]:
            course = found(db.one("SELECT id FROM courses WHERE course_code=%s", (item["course_code"],)), "同步课程未配置")
            db.execute(
                """INSERT INTO study_records (owner_id,course_id,studied_on,minutes,exam_score,completed,external_key)
                   VALUES (%s,%s,%s,%s,%s,%s,%s) AS incoming
                   ON DUPLICATE KEY UPDATE minutes=IF(study_records.owner_id=incoming.owner_id,incoming.minutes,study_records.minutes),
                   exam_score=IF(study_records.owner_id=incoming.owner_id,incoming.exam_score,study_records.exam_score),
                   completed=IF(study_records.owner_id=incoming.owner_id,incoming.completed,study_records.completed)""",
                (actor["id"], course["id"], item["studied_on"], item["minutes"], item.get("exam_score"),
                 item["completed"], item["external_key"]),
            )
    except (httpx.HTTPError, KeyError, ValueError, RuntimeError):
        require(False, "车管所学习记录同步失败", 502)
    audit(db, actor["id"], "learning_sync")
    return learning(db, actor)
