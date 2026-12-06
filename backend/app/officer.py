from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Request
from pydantic import Field

from .auth import Db, role
from .cases import VIOLATION_SELECT, add_points, decision, new_violation, officer_jurisdiction, queue_refund
from .common import Coordinates, Input, audit, found, notify_owner, number, plate, require
from .db import now
from .files import pdf
from .owner import Sign, appeal_details, decision_pdf
from .uploads import accessible_uploads, attach

router = APIRouter(prefix="/api", tags=["交警与审核"])
Officer = Annotated[dict, role("officer", permission="officer.enforcement")]
AdminReview = Annotated[dict, role("admin", permission="admin.intakes")]
Window = Annotated[dict, role("officer", "admin", permission="window.service")]


class OfficerProfile(Input):
    phone: str | None = Field(None, max_length=30)
    gender: str | None = Field(None, max_length=12)


class Intake(Coordinates):
    type_id: int = Field(gt=0)
    source: Literal["monitor", "field"]
    plate_no: str | None = Field(default=None, max_length=20)
    plate_color: str | None = Field(default=None, max_length=20)
    vehicle_type: str | None = Field(default=None, max_length=30)
    vehicle_id: int | None = Field(default=None, gt=0)
    device_id: int | None = Field(default=None, gt=0)
    occurred_at: datetime
    road: str = Field(max_length=150)
    road_position: str | None = Field(default=None, max_length=100)
    region: str = Field(max_length=100)
    subject_name: str | None = Field(default=None, max_length=80)
    subject_identity: str | None = Field(default=None, max_length=32)
    description: str = Field(max_length=4000)
    fine: Decimal = Field(ge=0, decimal_places=2, max_digits=10)
    points: int = Field(ge=0, le=12)
    recorder_no: str | None = Field(default=None, max_length=60)
    upload_ids: list[int] = Field(default_factory=list, max_length=12)


class Review(Input):
    outcome: Literal["approve", "return"]
    notes: str = Field(max_length=4000)


class AppealReview(Input):
    action: Literal["start", "supplement", "accepted", "rejected", "partial"]
    notes: str = Field(max_length=4000)
    fine: Decimal | None = Field(default=None, ge=0, decimal_places=2, max_digits=10)
    points: int | None = Field(default=None, ge=0, le=12)


class FieldAction(Input):
    kind: Literal["detain_license", "detain_registration", "tow"]
    reason: str = Field(max_length=250)
    happened_at: datetime
    expected_return_at: datetime | None = None
    moved_to: str | None = Field(None, max_length=150)
    parking_lot: str | None = Field(None, max_length=150)
    notice_channel: str | None = Field(None, max_length=30)


@router.get("/officer/profile")
def profile(db: Db, actor: Officer):
    result = officer_jurisdiction(db, actor["id"])
    result["brigade_name"] = db.one("SELECT name FROM departments WHERE id=%s", (result["parent_id"],))
    return result


@router.patch("/officer/profile")
def edit_profile(data: OfficerProfile, db: Db, actor: Officer):
    db.update("officers", data.model_dump(exclude_unset=True), "account_id", actor["id"])
    audit(db, actor["id"], "officer_profile_edit")
    return profile(db, actor)


@router.get("/officer/catalog")
def catalog(db: Db, actor: Officer):
    officer = officer_jurisdiction(db, actor["id"])
    return {
        "region": officer["region"],
        "types": db.all(
            """SELECT t.* FROM violation_types t JOIN law_articles a ON a.id=t.article_id
               WHERE t.active=1 AND a.active=1 ORDER BY t.code""",
        ),
        "devices": db.all("SELECT id,device_no,road,status FROM devices WHERE region=%s ORDER BY id", (officer["region"],)),
    }


def intake_data(db, data, officer_id, upload_actor):
    officer = officer_jurisdiction(db, officer_id)
    require(data.region == officer["region"], "录入区域超出所属辖区", 403)
    require(data.occurred_at.tzinfo is None and data.occurred_at <= now(), "请输入本地时间，违章时间不能晚于当前时间", 422)
    kind = found(db.one(
        """SELECT t.* FROM violation_types t JOIN law_articles a ON a.id=t.article_id
           WHERE t.id=%s AND t.active=1 AND a.active=1""",
        (data.type_id,),
    ), "请选用有效的违法代码")
    require(kind["fine_min"] <= data.fine <= kind["fine_max"] and data.points == kind["points"],
            "罚款或记分与违章类型库不符", 422)
    vehicle = None
    if kind["category"] == "motor":
        if data.plate_no:
            sql = "SELECT id,plate_color,vehicle_type FROM vehicles WHERE plate_no=%s"
            params = [plate(data.plate_no)]
            if data.plate_color:
                sql += " AND plate_color=%s"
                params.append(data.plate_color)
            options = db.all(sql, params)
            require(len(options) == 1, "车辆库没有唯一匹配的车牌，请补充车牌颜色或联系管理员", 422)
            vehicle = options[0]
        elif data.vehicle_id:
            vehicle = found(db.one("SELECT id,vehicle_type FROM vehicles WHERE id=%s", (data.vehicle_id,)), "车辆不存在")
        require(vehicle, "机动车违法须填写车牌号", 422)
        require(not data.vehicle_type or data.vehicle_type == vehicle["vehicle_type"], "车辆类型与车辆库不一致", 422)
        require(not data.vehicle_id or data.vehicle_id == vehicle["id"], "车辆 ID 与车牌不一致", 422)
    else:
        require(data.subject_identity and data.subject_name, "非机动车或行人违法须登记当事人姓名与证件", 422)
        require(not data.plate_no and not data.vehicle_id, "此类型无需机动车车牌", 422)
    rows = accessible_uploads(db, upload_actor, data.upload_ids)
    images = sum(row["mime"].startswith("image/") for row in rows)
    videos = sum(row["mime"] == "video/mp4" for row in rows)
    require(len(rows) == images + videos, "执法证据只接受图片或 MP4", 422)
    if data.source == "monitor":
        require(data.device_id, "电子监控记录须选监控设备", 422)
        device = found(db.one("SELECT region FROM devices WHERE id=%s", (data.device_id,)), "设备不存在")
        require(device["region"] == data.region, "设备不在该录入辖区", 422)
        require(images >= 2 or videos >= 1, "监控证据至少两张照片或一段 MP4", 422)
    else:
        require(data.recorder_no and videos >= 1, "现场执法须填写记录仪编号并上传 MP4", 422)
    fields = data.model_dump(exclude={"plate_no", "plate_color", "vehicle_type", "vehicle_id", "upload_ids"})
    return {**fields, "officer_id": officer_id, "vehicle_id": vehicle["id"] if vehicle else None, "status": "submitted"}


def save_intake(db, data, officer_id, upload_actor, intake_id=None):
    fields = intake_data(db, data, officer_id, upload_actor)
    resubmitted = intake_id is not None
    if intake_id:
        current = found(db.one("SELECT * FROM violation_intakes WHERE id=%s AND officer_id=%s FOR UPDATE", (intake_id, officer_id)))
        require(current["status"] == "returned", "仅退回的记录可以重新提交", 409)
        db.execute("DELETE FROM intake_evidence WHERE intake_id=%s", (intake_id,))
        # 放弃退回前签署的现场文书，复核完成后可重新出具。
        db.execute("DELETE FROM field_citations WHERE intake_id=%s", (intake_id,))
        db.update("violation_intakes", fields, "id", intake_id)
    else:
        intake_id = db.insert("violation_intakes", fields)
    attach(db, upload_actor, "intake_evidence", "intake_id", intake_id, data.upload_ids)
    audit(db, upload_actor, "intake_resubmit" if resubmitted else "intake_submit", intake_id)
    return {"id": intake_id, "status": "submitted"}


INTAKE_SELECT = """
    SELECT i.*,v.plate_no,v.plate_color,v.vehicle_type,t.code,t.name AS type_name,
           t.procedure_kind,d.device_no,d.status AS device_status,c.citation_no,o.full_name AS officer_name,
           x.id AS violation_id,x.violation_no,dc.decision_no,
           (SELECT outcome FROM intake_reviews r WHERE r.intake_id=i.id ORDER BY r.id DESC LIMIT 1) AS last_outcome,
           (SELECT stage FROM intake_reviews r WHERE r.intake_id=i.id ORDER BY r.id DESC LIMIT 1) AS last_stage
    FROM violation_intakes i LEFT JOIN vehicles v ON v.id=i.vehicle_id
    JOIN violation_types t ON t.id=i.type_id JOIN officers o ON o.account_id=i.officer_id
    LEFT JOIN devices d ON d.id=i.device_id LEFT JOIN field_citations c ON c.intake_id=i.id
    LEFT JOIN violations x ON x.intake_id=i.id LEFT JOIN decisions dc ON dc.violation_id=x.id
"""


@router.get("/officer/intakes")
def own_intakes(db: Db, actor: Officer):
    return db.all(INTAKE_SELECT + " WHERE i.officer_id=%s ORDER BY i.id DESC LIMIT 100", (actor["id"],))


@router.post("/officer/intakes")
def create_intake(data: Intake, db: Db, actor: Officer):
    return save_intake(db, data, actor["id"], actor["id"])


@router.put("/officer/intakes/{intake_id}")
def retry_intake(intake_id: int, data: Intake, db: Db, actor: Officer):
    return save_intake(db, data, actor["id"], actor["id"], intake_id)


def intake_detail(db, row):
    row["evidence"] = db.all(
        """SELECT u.id,u.original_name,u.mime FROM intake_evidence e JOIN uploads u ON e.upload_id=u.id
           WHERE e.intake_id=%s ORDER BY u.id""", (row["id"],),
    )
    row["reviews"] = db.all(
        "SELECT stage,outcome,notes,reviewed_at FROM intake_reviews WHERE intake_id=%s ORDER BY id", (row["id"],),
    )
    row["field_actions"] = db.all("SELECT * FROM field_actions WHERE intake_id=%s ORDER BY id", (row["id"],))
    return row


@router.get("/officer/intakes/{intake_id}")
def own_intake(intake_id: int, db: Db, actor: Officer):
    return intake_detail(db, found(db.one(INTAKE_SELECT + " WHERE i.id=%s AND i.officer_id=%s", (intake_id, actor["id"]))))


def leads(officer):
    require(officer["rank_code"] in ("squad_lead", "brigade_lead"), "该操作需要中队长或大队长权限", 403)


@router.get("/officer/reviews")
def review_queue(db: Db, actor: Officer):
    supervisor = officer_jurisdiction(db, actor["id"])
    leads(supervisor)
    return db.all(
        INTAKE_SELECT + """ WHERE i.status='submitted' AND i.officer_id<>%s AND (
              o.department_id=%s OR (SELECT parent_id FROM departments WHERE id=o.department_id)=%s)
              AND NOT EXISTS (SELECT 1 FROM intake_reviews r WHERE r.intake_id=i.id
                  AND r.id=(SELECT MAX(r2.id) FROM intake_reviews r2 WHERE r2.intake_id=i.id)
                  AND r.stage='supervisor' AND r.outcome='approve')
              ORDER BY i.id DESC LIMIT 100""",
        (actor["id"], supervisor["department_id"], supervisor["department_id"]),
    )


@router.get("/officer/reviews/{intake_id}")
def supervisor_detail(intake_id: int, db: Db, actor: Officer):
    supervisor = officer_jurisdiction(db, actor["id"])
    leads(supervisor)
    row = found(db.one(INTAKE_SELECT + " WHERE i.id=%s", (intake_id,)))
    subordinate = officer_jurisdiction(db, row["officer_id"])
    require(supervisor["department_id"] in (subordinate["department_id"], subordinate["parent_id"]),
            "该记录不属于当前大队或中队", 403)
    return intake_detail(db, row)


def review(db, intake_id, data, actor_id, stage):
    row = found(db.one("SELECT * FROM violation_intakes WHERE id=%s FOR UPDATE", (intake_id,)))
    require(row["status"] == "submitted", "该录入单当前不能审核", 409)
    last = db.one("SELECT * FROM intake_reviews WHERE intake_id=%s ORDER BY id DESC LIMIT 1", (intake_id,))
    first_approved = last and last["stage"] == "supervisor" and last["outcome"] == "approve"
    if stage == "supervisor":
        supervisor = officer_jurisdiction(db, actor_id)
        subordinate = officer_jurisdiction(db, row["officer_id"])
        leads(supervisor)
        require(actor_id != row["officer_id"] and not first_approved, "不能自审或重复初审", 409)
        require(supervisor["department_id"] in (subordinate["department_id"], subordinate["parent_id"]),
                "不属于当前大队或中队", 403)
    else:
        require(first_approved, "请先由交警上级完成初审", 409)
    if row["device_id"] and data.outcome == "approve":
        device = found(db.one("SELECT status FROM devices WHERE id=%s FOR UPDATE", (row["device_id"],)))
        require(device["status"] == "normal", "设备故障、维护或停用，暂停通过审核", 409)
    db.insert("intake_reviews", {
        "intake_id": intake_id, "reviewer_id": actor_id, "stage": stage, "outcome": data.outcome, "notes": data.notes,
    })
    audit(db, actor_id, f"intake_review_{stage}", intake_id, details={"outcome": data.outcome})
    if data.outcome == "return":
        db.update("violation_intakes", {"status": "returned"}, "id", intake_id)
        return {"status": "returned"}
    if stage == "admin":
        violation_id, violation_no = new_violation(db, row, actor_id)
        citation = db.one("SELECT * FROM field_citations WHERE intake_id=%s", (intake_id,))
        if citation:
            current = found(db.one(VIOLATION_SELECT + " WHERE v.id=%s", (violation_id,)))
            decision(db, current, citation["issued_by"], "field", citation["signature"], citation["citation_no"])
        return {"status": "approved", "violation_id": violation_id, "violation_no": violation_no}
    return {"status": "supervisor_approved"}


@router.post("/officer/reviews/{intake_id}")
def supervisor_review(intake_id: int, data: Review, db: Db, actor: Officer):
    return review(db, intake_id, data, actor["id"], "supervisor")


@router.get("/admin/intakes")
def admin_queue(db: Db, actor: AdminReview):
    return db.all(INTAKE_SELECT + " ORDER BY i.id DESC LIMIT 100")


@router.get("/admin/intakes/{intake_id}")
def admin_intake(intake_id: int, db: Db, actor: AdminReview):
    return intake_detail(db, found(db.one(INTAKE_SELECT + " WHERE i.id=%s", (intake_id,))))


@router.post("/admin/intakes/{intake_id}")
def admin_review(intake_id: int, data: Review, db: Db, actor: AdminReview):
    return review(db, intake_id, data, actor["id"], "admin")


def field_intake(db, intake_id, officer_id):
    row = found(db.one("SELECT * FROM violation_intakes WHERE id=%s AND officer_id=%s FOR UPDATE", (intake_id, officer_id)))
    require(row["source"] == "field", "仅现场执法记录可办理现场业务")
    return row


@router.post("/officer/intakes/{intake_id}/actions")
def field_action(intake_id: int, data: FieldAction, db: Db, actor: Officer):
    row = field_intake(db, intake_id, actor["id"])
    if data.kind == "tow":
        require(data.moved_to and data.parking_lot and data.notice_channel, "拖移需填写去向、停车场和通知方式", 422)
    else:
        require(data.expected_return_at is not None, "请填写预计返还时间", 422)
    require(data.happened_at.tzinfo is None and (
        data.expected_return_at is None or (
            data.expected_return_at.tzinfo is None and data.expected_return_at >= data.happened_at
        )
    ), "请填写有效的本地时间和预计返还时间", 422)
    action_id = db.insert("field_actions", {
        **data.model_dump(), "intake_id": intake_id, "officer_id": actor["id"], "recorder_no": row["recorder_no"],
    })
    audit(db, actor["id"], "field_action", action_id)
    return {"id": action_id}


@router.post("/officer/intakes/{intake_id}/citation")
def issue_field(intake_id: int, data: Sign, db: Db, actor: Officer):
    row = field_intake(db, intake_id, actor["id"])
    kind = found(db.one("SELECT procedure_kind FROM violation_types WHERE id=%s", (row["type_id"],)))
    require(kind["procedure_kind"] == "simple", "一般程序需到窗口处理", 409)
    issued = db.one("SELECT citation_no FROM field_citations WHERE intake_id=%s", (intake_id,))
    if issued:
        return issued
    if row["status"] == "approved":
        case = found(db.one(VIOLATION_SELECT + " WHERE v.intake_id=%s", (intake_id,)))
        return decision(db, case, actor["id"], "field", data.signature)
    require(row["status"] == "submitted", "退回的录入单需修正后再开具", 409)
    citation_no = number("D")
    db.insert("field_citations", {"intake_id": intake_id, "citation_no": citation_no, "signature": data.signature, "issued_by": actor["id"]})
    audit(db, actor["id"], "field_citation", citation_no)
    return {"citation_no": citation_no, "status": "awaiting_review"}


@router.get("/officer/intakes/{intake_id}/citation")
def field_pdf(intake_id: int, request: Request, db: Db, actor: Officer):
    case = db.one(VIOLATION_SELECT + " WHERE v.intake_id=%s", (intake_id,))
    row = field_intake(db, intake_id, actor["id"])
    if case and case["decision_id"]:
        return decision_pdf(db, case, request)
    citation = found(db.one("SELECT * FROM field_citations WHERE intake_id=%s", (intake_id,)), "现场文书尚未签署")
    no = citation["citation_no"]
    link = f"{str(request.base_url).rstrip('/')}/#/pages/index/index?decision={no}"
    return pdf("现场简易程序处罚决定书（待审核）", [
        ["课程演示文书，二次审核后可缴费"], ["编号", no], ["签名", citation["signature"]],
        ["罚款金额", row["fine"]], ["记分", row["points"]], ["开具时间", citation["issued_at"]],
    ], no, qr_url=link)


@router.get("/window/violations")
def window_list(db: Db, actor: Window, query: str = ""):
    conditions, params = [], []
    if actor["role"] == "officer":
        conditions.append("i.region=%s")
        params.append(officer_jurisdiction(db, actor["id"])["region"])
    if query:
        conditions.append("(v.violation_no=%s OR vc.plate_no=%s OR d.decision_no=%s)")
        params += [query.strip().upper()] * 3
    sql = VIOLATION_SELECT + (" WHERE " + " AND ".join(conditions) if conditions else "")
    return db.all(sql + " ORDER BY v.id DESC LIMIT 100", params)


@router.post("/window/violations/{violation_id}/confirm")
def window_confirm(violation_id: int, data: Sign, db: Db, actor: Window):
    found(db.one("SELECT id FROM violations WHERE id=%s FOR UPDATE", (violation_id,)))
    case = found(db.one(VIOLATION_SELECT + " WHERE v.id=%s", (violation_id,)))
    if actor["role"] == "officer":
        require(officer_jurisdiction(db, actor["id"])["region"] == case["region"], "超出窗口辖区", 403)
    return decision(db, case, actor["id"], "window", data.signature)


@router.get("/officer/appeals")
def appeal_queue(db: Db, actor: Officer):
    officer = officer_jurisdiction(db, actor["id"])
    return db.all(
        """SELECT a.id,a.appeal_no,a.kind,a.status,a.created_at,v.violation_no,v.type_name,i.road,i.region
           FROM appeals a JOIN violations v ON v.id=a.violation_id JOIN violation_intakes i ON i.id=v.intake_id
           WHERE i.region=%s ORDER BY a.id DESC LIMIT 100""",
        (officer["region"],),
    )


def officer_appeal(db, appeal_id, actor_id):
    officer = officer_jurisdiction(db, actor_id)
    appeal = found(db.one("SELECT * FROM appeals WHERE id=%s", (appeal_id,)))
    case = found(db.one(VIOLATION_SELECT + " WHERE v.id=%s", (appeal["violation_id"],)))
    require(officer["region"] == case["region"], "该申诉不属于当前辖区", 403)
    return appeal, case


@router.get("/officer/appeals/{appeal_id}")
def officer_appeal_detail(appeal_id: int, db: Db, actor: Officer):
    appeal, case = officer_appeal(db, appeal_id, actor["id"])
    intake = intake_detail(db, found(db.one(INTAKE_SELECT + " WHERE i.id=%s", (case["intake_id"],))))
    return {
        **appeal_details(db, appeal), "violation": case, "original_evidence": intake["evidence"],
        "calibrations": db.all("SELECT * FROM calibrations WHERE device_id=%s ORDER BY calibrated_on DESC LIMIT 20", (case["device_id"],)),
        "signals": db.all(
            """SELECT * FROM signal_logs WHERE road=%s AND (road_position<=>%s)
               AND recorded_at BETWEEN DATE_SUB(%s, INTERVAL 10 MINUTE) AND DATE_ADD(%s, INTERVAL 10 MINUTE)
               ORDER BY recorded_at LIMIT 50""",
            (case["road"], case["road_position"], case["occurred_at"], case["occurred_at"]),
        ),
    }


@router.post("/officer/appeals/{appeal_id}")
def officer_appeal_review(appeal_id: int, data: AppealReview, db: Db, actor: Officer):
    # 锁顺序与车主操作一致，先锁违章，再锁申诉。
    pointer = found(db.one("SELECT violation_id FROM appeals WHERE id=%s", (appeal_id,)))
    found(db.one("SELECT id FROM violations WHERE id=%s FOR UPDATE", (pointer["violation_id"],)))
    appeal = found(db.one("SELECT * FROM appeals WHERE id=%s FOR UPDATE", (appeal_id,)))
    case = found(db.one(VIOLATION_SELECT + " WHERE v.id=%s", (appeal["violation_id"],)))
    officer = officer_jurisdiction(db, actor["id"])
    require(case["region"] == officer["region"], "该申诉不属于当前辖区", 403)
    require(appeal["status"] in ("pending", "reviewing"), "当前申诉不能审核", 409)
    require(appeal["assigned_to"] in (None, actor["id"]), "该申诉已由其他交警受理", 409)
    require(data.action != "start" or appeal["status"] == "pending", "该申诉已经受理", 409)
    status = "reviewing" if data.action == "start" else data.action
    updates = {"status": status, "assigned_to": actor["id"]}
    refund = None
    if status in ("accepted", "partial"):
        full = status == "accepted"
        new_fine, new_points = (Decimal("0"), 0) if full else (data.fine, data.points)
        require(
            new_fine is not None and new_points is not None
            and new_fine <= case["fine"] and new_points <= case["points"]
            and (full or new_fine < case["fine"] or new_points < case["points"]),
            "部分成立须填写调整金额和记分，且至少调减一项", 422,
        )
        updates.update({"adjusted_fine": new_fine, "adjusted_points": new_points})
        case_updates = {"fine": new_fine, "points": new_points}
        if full:
            case_updates["status"] = "revoked"
        db.update("violations", case_updates, "id", case["id"])
        if case["decision_id"] and case["liable_owner_id"] and case["points"] != new_points:
            add_points(db, case["liable_owner_id"], case["id"], new_points - case["points"], "appeal", f"appeal:{appeal_id}")
        refund = queue_refund(db, case, appeal_id, new_fine, full)
    db.update("appeals", updates, "id", appeal_id)
    db.insert("appeal_actions", {
        "appeal_id": appeal_id, "actor_id": actor["id"], "action_code": status, "notes": data.notes,
    })
    notify_owner(db, appeal["owner_id"], f"appeal:{appeal_id}:{status}", "申诉进度更新", f"{appeal['appeal_no']}：{data.notes}")
    audit(db, actor["id"], "appeal_review", appeal_id, details={"status": status})
    return {"status": status, "refund_no": refund}


@router.get("/officer/statistics")
def officer_stats(db: Db, actor: Officer):
    officer = officer_jurisdiction(db, actor["id"])
    month = now().date().replace(day=1)
    personal = db.one(
        """SELECT (SELECT COUNT(*) FROM violation_intakes WHERE officer_id=%s AND created_at >= %s) AS entered,
           COUNT(*) AS resolved, SUM(action_code='rejected') as maintained
           FROM appeal_actions WHERE actor_id=%s AND created_at >= %s
           AND action_code IN ('accepted','rejected','partial')""",
        (actor["id"], month, actor["id"], month),
    )
    personal["effectiveness"] = round((personal["maintained"] or 0) / personal["resolved"] * 100, 2) if personal["resolved"] else None
    members = []
    if officer["rank_code"] in ("squad_lead", "brigade_lead"):
        members = db.all(
            """SELECT o.full_name,d.name AS department_name,COUNT(i.id) AS entered,
               (SELECT COUNT(*) FROM appeal_actions a WHERE a.actor_id=o.account_id AND a.created_at>=%s
                AND a.action_code IN ('accepted','rejected','partial')) AS resolved
               FROM officers o JOIN departments d ON d.id=o.department_id
               LEFT JOIN violation_intakes i ON i.officer_id=o.account_id AND i.created_at>=%s
               WHERE d.id=%s OR d.parent_id=%s GROUP BY o.account_id,o.full_name,d.name
               ORDER BY entered DESC,resolved DESC,o.full_name""",
            (month, month, officer["department_id"], officer["department_id"]),
        )
    return {"start": month, "personal": personal, "members": members}
