from datetime import date
from typing import Annotated, Literal

import httpx
from fastapi import APIRouter, HTTPException, Query
from pydantic import Field, ValidationError

from .auth import Db, role
from .cases import VIOLATION_SELECT
from .common import Input, as_json, audit, decode, found, notify_owner, number, password_hash, plate, require
from .integrations import call, enqueue, mode
from .officer import Intake, save_intake
from .owner import VehicleBinding

router = APIRouter(prefix="/api/admin", tags=["管理员"])
Accounts = Annotated[dict, role("admin", permission="admin.accounts")]
Integrations = Annotated[dict, role("admin", permission="admin.integrations")]
Imports = Annotated[dict, role("admin", permission="admin.intakes")]
PERMISSIONS = {
    "owner": {"owner.service"},
    "officer": {"officer.enforcement", "window.service"},
    "admin": {"admin.accounts", "admin.intakes", "admin.catalog", "admin.statistics", "admin.integrations", "window.service"},
}


class OwnerProfile(Input):
    full_name: str = Field(max_length=80)
    identity_no: str = Field(max_length=32)
    phone: str | None = Field(default=None, max_length=30)
    email: str | None = Field(default=None, max_length=160)
    license_no: str | None = Field(default=None, max_length=40)
    license_class: str | None = Field(default=None, max_length=30)
    license_valid_until: date | None = None
    points_opening: int = Field(default=0, ge=0, le=300)
    cycle_start: date | None = None
    address: str | None = Field(default=None, max_length=250)
    notify_sms: bool = False
    notify_app: bool = True
    notify_email: bool = False


class PoliceProfile(Input):
    full_name: str = Field(max_length=80)
    badge_no: str = Field(max_length=40)
    gender: str | None = Field(default=None, max_length=12)
    department_id: int = Field(gt=0)
    rank_code: Literal["officer", "assistant", "squad_lead", "brigade_lead"]
    phone: str | None = Field(default=None, max_length=30)
    enforcement_no: str = Field(max_length=40)
    jurisdiction: str | None = Field(default=None, max_length=250)


class NewAccount(Input):
    username: str = Field(pattern=r"^[A-Za-z0-9_.-]{3,50}$")
    password: str = Field(min_length=8, max_length=100)
    role: Literal["owner", "officer", "admin"]
    profile: dict | None = None


class UpdateAccount(Input):
    active: bool | None = None
    profile: dict | None = None
    permissions: list[str] | None = Field(default=None, max_length=15)


class Password(Input):
    password: str = Field(min_length=8, max_length=100)


class Reminder(Input):
    overdue_days: int = Field(default=0, ge=0, le=365)
    body: str = Field(max_length=400)


class Batch(Input):
    officer_id: int = Field(gt=0)
    records: list[dict] = Field(min_length=1, max_length=50)


class Court(Input):
    action: Literal["case_status", "refer_case"]
    reason: str | None = Field(default=None, max_length=250)


def profile_values(role_code, data):
    if role_code == "owner":
        return "owners", OwnerProfile.model_validate(data).model_dump()
    if role_code == "officer":
        return "officers", PoliceProfile.model_validate(data).model_dump()
    require(data is None, "管理员无需单独的档案", 422)
    return None, {}


@router.get("/departments")
def departments(db: Db, actor: Accounts):
    return db.all("SELECT * FROM departments ORDER BY parent_id,id")


@router.get("/accounts")
def accounts(db: Db, actor: Accounts, role_code: str = "", active: bool | None = None,
             start: date | None = None, end: date | None = None, min_violations: int | None = Query(None, ge=0),
             department_id: int | None = None, enforcement_no: str = "", page: int = Query(1, ge=1, le=10000)):
    require(not start or not end or start <= end, "注册时间范围无效", 422)
    sql = """SELECT a.id,a.username,a.role,a.active,a.permissions,a.created_at,
                    COALESCE(o.full_name,p.full_name) AS full_name,d.name AS department_name,p.enforcement_no,
                    (SELECT COUNT(*) FROM violations v WHERE v.liable_owner_id=o.account_id AND v.status<>'revoked') AS violations
             FROM accounts a LEFT JOIN owners o ON o.account_id=a.id LEFT JOIN officers p ON p.account_id=a.id
             LEFT JOIN departments d ON d.id=p.department_id WHERE 1=1"""
    params = []
    for condition, value in (
        ("a.role=%s", role_code or None), ("a.active=%s", active), ("a.created_at >= %s", start),
        ("a.created_at < DATE_ADD(%s, INTERVAL 1 DAY)", end), ("p.enforcement_no=%s", enforcement_no or None),
    ):
        if value is not None:
            sql += " AND " + condition
            params.append(value)
    if department_id is not None:
        sql += " AND (p.department_id=%s OR d.parent_id=%s)"
        params += [department_id, department_id]
    if min_violations is not None:
        sql = f"SELECT * FROM ({sql}) filtered WHERE violations >= %s"
        params.append(min_violations)
    results = db.all(sql + " ORDER BY id DESC LIMIT 50 OFFSET %s", (*params, (page - 1) * 50))
    for row in results:
        row["permissions"] = decode(row["permissions"])
    return results


@router.get("/accounts/{account_id}")
def account_detail(account_id: int, db: Db, actor: Accounts):
    row = found(db.one("SELECT id,username,role,active,permissions,created_at FROM accounts WHERE id=%s", (account_id,)))
    row["permissions"] = decode(row["permissions"])
    if row["role"] in ("owner", "officer"):
        table = "owners" if row["role"] == "owner" else "officers"
        row["profile"] = db.one(f"SELECT * FROM {table} WHERE account_id=%s", (account_id,))
    return row


@router.post("/accounts")
def create_account(data: NewAccount, db: Db, actor: Accounts):
    require(actor["permissions"] is None or data.role != "admin", "受限管理员不能创建管理员账号", 403)
    require(data.role == "admin" or data.profile is not None, "请填写对应角色的档案", 422)
    table, profile = profile_values(data.role, data.profile)
    row_id = db.insert("accounts", {
        "username": data.username, "role": data.role, "password_hash": password_hash(data.password),
    })
    if table:
        db.insert(table, {"account_id": row_id, **profile})
    audit(db, actor["id"], "account_create", row_id)
    return {"id": row_id}


@router.patch("/accounts/{account_id}")
def edit_account(account_id: int, data: UpdateAccount, db: Db, actor: Accounts):
    current = found(db.one("SELECT id,role FROM accounts WHERE id=%s FOR UPDATE", (account_id,)))
    require(actor["permissions"] is None or current["role"] != "admin", "受限管理员不能修改管理员账号", 403)
    if data.profile is not None:
        table, profile = profile_values(current["role"], data.profile)
        existing = db.one(f"SELECT * FROM {table} WHERE account_id=%s FOR UPDATE", (account_id,))
        if table == "owners" and existing["identity_no"] != profile["identity_no"]:
            require(not db.one("SELECT 1 FROM vehicle_bindings WHERE owner_id=%s LIMIT 1", (account_id,)),
                    "更改实名认证前请解除车辆绑定", 409)
        db.update(table, profile, "account_id", account_id)
    fields = {}
    if data.active is not None:
        require(account_id != actor["id"] or data.active, "不能禁用当前账号", 409)
        fields["active"] = data.active
    if "permissions" in data.model_fields_set:
        require(account_id != actor["id"], "不能修改当前账号的权限", 409)
        require(data.permissions is None or set(data.permissions) <= PERMISSIONS[current["role"]], "无效权限编码", 422)
        fields["permissions"] = None if data.permissions is None else as_json(sorted(set(data.permissions)))
    db.update("accounts", fields, "id", account_id)
    if fields:
        db.execute("DELETE FROM sessions WHERE account_id=%s", (account_id,))
    audit(db, actor["id"], "account_edit", account_id, details={"fields": list(fields), "profile_edited": data.profile is not None})
    return account_detail(account_id, db, actor)


@router.put("/accounts/{account_id}/password")
def reset_password(account_id: int, data: Password, db: Db, actor: Accounts):
    target = found(db.one("SELECT role FROM accounts WHERE id=%s FOR UPDATE", (account_id,)))
    require(actor["permissions"] is None or target["role"] != "admin", "受限管理员不能重置管理员账号", 403)
    db.update("accounts", {"password_hash": password_hash(data.password)}, "id", account_id)
    db.execute("DELETE FROM sessions WHERE account_id=%s", (account_id,))
    audit(db, actor["id"], "account_reset_password", account_id)
    return {"ok": True}


@router.get("/vehicles")
def vehicles(db: Db, actor: Accounts, keyword: str = "", page: int = Query(1, ge=1, le=10000)):
    search = f"%{keyword}%"
    return db.all(
        """SELECT v.*,(SELECT GROUP_CONCAT(b.owner_id ORDER BY b.owner_id) FROM vehicle_bindings b
                       WHERE b.vehicle_id=v.id) AS bound_to
           FROM vehicles v WHERE plate_no LIKE %s OR vin LIKE %s ORDER BY v.id DESC LIMIT 50 OFFSET %s""",
        (search, search, (page - 1) * 50),
    )


def vehicle_values(data):
    values = data.model_dump()
    values["plate_no"] = plate(values["plate_no"])
    values["vin"] = values["vin"].upper()
    require(all(values[name] for name in ("vehicle_type", "usage_type", "registered_on")), "请填写车辆类型、使用性质及注册日期", 422)
    return values


@router.post("/vehicles")
def create_vehicle(data: VehicleBinding, db: Db, actor: Accounts):
    vehicle_id = db.insert("vehicles", vehicle_values(data))
    audit(db, actor["id"], "vehicle_create", vehicle_id)
    return {"id": vehicle_id}


@router.put("/vehicles/{vehicle_id}")
def edit_vehicle(vehicle_id: int, data: VehicleBinding, db: Db, actor: Accounts):
    previous = found(db.one("SELECT * FROM vehicles WHERE id=%s FOR UPDATE", (vehicle_id,)))
    values = vehicle_values(data)
    if values["registered_owner_identity"] != previous["registered_owner_identity"] or values["usage_type"] != "非营运":
        require(not db.one("SELECT 1 FROM vehicle_bindings WHERE vehicle_id=%s LIMIT 1", (vehicle_id,)),
                "请先解除车辆绑定再修改归属或改为营运", 409)
    db.update("vehicles", values, "id", vehicle_id)
    audit(db, actor["id"], "vehicle_edit", vehicle_id)
    return {"id": vehicle_id}


@router.delete("/vehicles/{vehicle_id}/bindings/{owner_id}")
def release_vehicle(vehicle_id: int, owner_id: int, db: Db, actor: Accounts):
    found(db.one("SELECT account_id FROM owners WHERE account_id=%s FOR UPDATE", (owner_id,)))
    db.execute("DELETE FROM vehicle_bindings WHERE owner_id=%s AND vehicle_id=%s", (owner_id, vehicle_id))
    audit(db, actor["id"], "vehicle_release", vehicle_id, details={"owner_id": owner_id})
    return {"ok": True}


@router.get("/logs")
def logs(db: Db, actor: Accounts, kind: str = "all", page: int = Query(1, ge=1, le=10000)):
    require(kind in ("all", "login", "operation"), "日志类别无效", 422)
    match = {"all": "", "login": " WHERE l.action_code='login'", "operation": " WHERE l.action_code<>'login'"}[kind]
    return db.all(
        "SELECT l.*,a.username FROM audit_logs l LEFT JOIN accounts a ON a.id=l.account_id" + match
        + " ORDER BY l.id DESC LIMIT 50 OFFSET %s",
        ((page - 1) * 50,),
    )


@router.post("/reminders")
def remind(data: Reminder, db: Db, actor: Accounts):
    batch_no = number("REM")
    rows = db.all(
        """SELECT DISTINCT b.owner_id
           FROM violations v JOIN vehicle_bindings b ON b.vehicle_id=v.vehicle_id JOIN accounts a ON a.id=b.owner_id
           WHERE v.status='unprocessed' AND a.active=1 AND v.due_on <= DATE_SUB(CURRENT_DATE, INTERVAL %s DAY)
           ORDER BY b.owner_id LIMIT 500""",
        (data.overdue_days,),
    )
    for row in rows:
        notify_owner(db, row["owner_id"], batch_no, "违章处理提醒", data.body)
    audit(db, actor["id"], "reminder_batch", batch_no, details={"recipients": len(rows)})
    return {"batch_no": batch_no, "recipients": len(rows)}


def precheck(db, raw, officer_id, actor_id):
    record = dict(raw)
    if "code" in record:
        code = record.pop("code")
        kind = found(db.one("SELECT id FROM violation_types WHERE code=%s AND active=1", (code,)), "未匹配到违法代码")
        require(not record.get("type_id") or record["type_id"] == kind["id"], "类型 ID 与违法代码不一致", 422)
        record["type_id"] = kind["id"]
    if not record.get("plate_no") and not record.get("vehicle_id") and not record.get("subject_identity"):
        demo_hint = record.pop("demo_plate_hint", None)
        demo_color = record.pop("demo_color_hint", None)
        attachments = record.get("upload_ids") or []
        result = call("monitor", "recognize_plate", {
            "upload_ids": attachments, "demo_plate_hint": demo_hint, "demo_color_hint": demo_color,
        })
        require(result.get("plate_no"), "OCR 未识别到车牌，请人工复核", 422)
        record["plate_no"] = result["plate_no"]
        if result.get("plate_color"):
            record["plate_color"] = result["plate_color"]
    else:
        record.pop("demo_plate_hint", None)
        record.pop("demo_color_hint", None)
    require(record.get("source") in (None, "monitor"), "批量导入只接受监控来源", 422)
    record["source"] = "monitor"
    intake = Intake.model_validate(record)
    return save_intake(db, intake, officer_id, actor_id)["id"]


def check_import(db, raw, officer, actor, import_id):
    db.execute("SAVEPOINT import_item")
    try:
        intake_id = precheck(db, raw, officer, actor)
    except (HTTPException, ValidationError, httpx.HTTPError, RuntimeError, TypeError, ValueError) as error:
        db.execute("ROLLBACK TO SAVEPOINT import_item")
        note = str(error.detail) if isinstance(error, HTTPException) else str(error) if isinstance(error, ValidationError) else "监控对接返回异常"
        db.update("import_items", {"status": "exception", "note": note[:2000]}, "id", import_id)
        return {"id": import_id, "status": "exception", "note": note[:2000]}
    db.update("import_items", {"status": "accepted", "intake_id": intake_id, "note": "已匹配车辆和代码，等待初审"}, "id", import_id)
    return {"id": import_id, "status": "accepted", "intake_id": intake_id}


@router.post("/imports")
def batch_import(data: Batch, db: Db, actor: Imports):
    found(db.one("SELECT account_id FROM officers WHERE account_id=%s", (data.officer_id,)), "录入人必须为交警")
    batch_no = number("IMP")
    items = []
    for raw in data.records:
        row_id = db.insert("import_items", {
            "batch_no": batch_no, "submitted_by": actor["id"], "officer_id": data.officer_id,
            "payload": as_json(raw), "status": "queued",
        })
        items.append(check_import(db, raw, data.officer_id, actor["id"], row_id))
    audit(db, actor["id"], "monitor_import", batch_no, details={"count": len(items)})
    return {"batch_no": batch_no, "items": items}


@router.get("/imports")
def imported(db: Db, actor: Imports):
    rows = db.all("SELECT * FROM import_items ORDER BY id DESC LIMIT 100")
    for row in rows:
        row["payload"] = decode(row["payload"])
    return rows


@router.put("/imports/{import_id}")
def correct_import(import_id: int, data: dict, db: Db, actor: Imports):
    row = found(db.one("SELECT * FROM import_items WHERE id=%s FOR UPDATE", (import_id,)))
    require(row["status"] == "exception", "仅异常记录可以人工修正", 409)
    db.update("import_items", {"payload": as_json(data)}, "id", import_id)
    audit(db, actor["id"], "monitor_import_correct", import_id)
    return check_import(db, data, row["officer_id"], actor["id"], import_id)


@router.get("/integrations")
def integrations(db: Db, actor: Integrations):
    rows = db.all(
        """SELECT id,event_key,provider,operation,status,attempts,last_error,
                  CASE WHEN provider='court' THEN response_body ELSE NULL END AS response_body,updated_at
           FROM integration_events ORDER BY id DESC LIMIT 100""",
    )
    for row in rows:
        row["response_body"] = decode(row["response_body"])
    return {"mode": mode(), "events": rows}


@router.post("/integrations/{event_id}/retry")
def retry_event(event_id: int, db: Db, actor: Integrations):
    updated = db.execute(
        "UPDATE integration_events SET status='pending',attempts=0,last_error=NULL WHERE id=%s AND status='failed'",
        (event_id,),
    )
    require(updated, "仅失败事件可重试", 409)
    audit(db, actor["id"], "integration_retry", event_id)
    return {"ok": True}


@router.post("/court/{violation_id}")
def court(violation_id: int, data: Court, db: Db, actor: Integrations):
    case = found(db.one(VIOLATION_SELECT + " WHERE v.id=%s", (violation_id,)))
    if data.action == "refer_case":
        require(data.reason and case["status"] == "processed" and case["payment_status"] != "paid",
                "移送须有有效处罚决定、尚未缴费且填写理由", 422)
    event_key = f"court:{violation_id}:{data.action}"
    if data.action == "case_status":
        event_key = event_key + ":" + number("CHECK")
    enqueue(db, event_key, "court", data.action, {
        "violation_no": case["violation_no"], "decision_no": case["decision_no"], "reason": data.reason,
    })
    audit(db, actor["id"], "court_" + data.action, violation_id)
    return {"event_key": event_key}
