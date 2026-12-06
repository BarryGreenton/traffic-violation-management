from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter

from .auth import Db, role
from .common import audit, require
from .files import excel, pdf

router = APIRouter(prefix="/api/admin/reports", tags=["统计报表"])
Stats = Annotated[dict, role("admin", permission="admin.statistics")]
GRAIN = {
    "day": "DATE(v.occurred_at)",
    "week": "YEARWEEK(v.occurred_at,3)",
    "month": "DATE_FORMAT(v.occurred_at,'%%Y-%%m')",
    "year": "YEAR(v.occurred_at)",
}


def ratio(n, d):
    return round(100 * (n or 0) / d, 2) if d else None


def scope(prefix, datetime_column, start, end, region, type_id):
    conditions = ["1=1"]
    args = []
    for expression, value in (
        (f"{datetime_column}>=%s", start), (f"{datetime_column}<DATE_ADD(%s,INTERVAL 1 DAY)", end),
        (f"{prefix}.region=%s", region or None), (f"{prefix}.type_id=%s", type_id),
    ):
        if value is not None:
            conditions.append(expression)
            args.append(value)
    return " AND ".join(conditions), args


def report(db, start, end, region, type_id, grain):
    require(not start or not end or start <= end, "统计开始日期不能晚于结束日期", 422)
    where, params = scope("i", "v.occurred_at", start, end, region, type_id)
    joined = " FROM violations v JOIN violation_intakes i ON i.id=v.intake_id"
    valid = f"{where} AND v.status<>'revoked'"
    bucket = GRAIN[grain]
    total = db.one(f"SELECT COUNT(*) AS total{joined} WHERE {valid}", params)["total"]
    trend = db.all(
        f"SELECT {bucket} AS period,COUNT(*) AS cases{joined} WHERE {valid} GROUP BY period ORDER BY period LIMIT 400",
        params,
    )
    types = db.all(
        f"""SELECT t.name AS name,t.code,COUNT(*) AS cases{joined} JOIN violation_types t ON t.id=v.type_id
            WHERE {valid} GROUP BY t.id,t.name,t.code ORDER BY cases DESC LIMIT 50""",
        params,
    )
    for item in types:
        item["percent"] = ratio(item["cases"], total)
    heat = db.all(
        f"""SELECT i.region,i.road,AVG(i.longitude) AS longitude,AVG(i.latitude) AS latitude,COUNT(*) AS cases{joined}
            WHERE {valid} GROUP BY i.region,i.road ORDER BY cases DESC LIMIT 100""",
        params,
    )
    vehicles = db.all(
        f"""SELECT vc.plate_no,vc.plate_color,COUNT(*) AS cases,SUM(v.status='unprocessed') AS unprocessed
            {joined} JOIN vehicles vc ON vc.id=v.vehicle_id WHERE {valid} GROUP BY vc.id,vc.plate_no,vc.plate_color
            ORDER BY cases DESC,unprocessed DESC LIMIT 30""",
        params,
    )
    repeat_unprocessed = db.all(
        f"""SELECT vc.plate_no,vc.plate_color,COUNT(*) AS cases{joined} JOIN vehicles vc ON vc.id=v.vehicle_id
            WHERE {where} AND v.status='unprocessed' GROUP BY vc.id,vc.plate_no,vc.plate_color HAVING COUNT(*)>=2
            ORDER BY cases DESC,vc.plate_no LIMIT 30""",
        params,
    )
    intake_where, intake_params = scope("i", "i.created_at", start, end, region, type_id)
    enforcement = db.all(
        f"""SELECT COALESCE(parent.name,d.name) AS brigade,COUNT(i.id) AS entered,
                   SUM(i.status='approved') AS approved,COUNT(DISTINCT CASE WHEN a.id IS NOT NULL THEN i.id END) AS disputed,
                   COUNT(DISTINCT CASE WHEN a.status IN ('accepted','rejected','partial') THEN a.id END) AS resolved,
                   COUNT(DISTINCT CASE WHEN a.status IN ('accepted','partial') THEN a.id END) AS successful
            FROM violation_intakes i JOIN officers o ON o.account_id=i.officer_id
            JOIN departments d ON d.id=o.department_id LEFT JOIN departments parent ON parent.id=d.parent_id
            LEFT JOIN violations v ON v.intake_id=i.id
            LEFT JOIN appeals a ON a.id=(SELECT MAX(aa.id) FROM appeals aa WHERE aa.violation_id=v.id)
            WHERE {intake_where} GROUP BY brigade ORDER BY entered DESC""",
        intake_params,
    )
    for row in enforcement:
        row["approval_rate"] = ratio(row["approved"], row["entered"])
        row["appeal_rate"] = ratio(row["disputed"], row["approved"])
        row["success_rate"] = ratio(row["successful"], row["resolved"])
    payment_scope, payment_params = scope("i", "p.paid_at", start, end, region, type_id)
    finance = db.one(
        f"""SELECT COALESCE(SUM(p.fine),0) AS principal,COALESCE(SUM(p.late_fee),0) AS late_fees,COUNT(*) AS orders
            FROM payments p JOIN decisions d ON d.id=p.decision_id JOIN violations v ON v.id=d.violation_id
            JOIN violation_intakes i ON i.id=v.intake_id WHERE p.status='paid' AND {payment_scope}""",
        payment_params,
    )
    refund_scope, refund_params = scope("i", "r.completed_at", start, end, region, type_id)
    finance["refunded"] = db.one(
        f"""SELECT COALESCE(SUM(r.amount),0) AS amount FROM refunds r JOIN appeals a ON a.id=r.appeal_id
            JOIN violations v ON v.id=a.violation_id JOIN violation_intakes i ON i.id=v.intake_id
            WHERE r.status='refunded' AND {refund_scope}""",
        refund_params,
    )["amount"]
    learning_where, learning_params = scope("s", "s.studied_on", start, end, "", None)
    learning = db.all(
        f"""SELECT c.kind,COUNT(DISTINCT s.owner_id) AS learners,COUNT(*) AS enrolments,
                   SUM(s.completed) AS completed,SUM(s.exam_score IS NOT NULL) AS exams,SUM(s.exam_score>=90) AS passes
            FROM study_records s JOIN courses c ON c.id=s.course_id WHERE {learning_where} GROUP BY c.kind""",
        learning_params,
    )
    for row in learning:
        row["completion_rate"] = ratio(row["completed"], row["enrolments"])
        row["pass_rate"] = ratio(row["passes"], row["exams"])
    return {
        "total": total, "trend": trend, "types": types, "heat": heat, "vehicles": vehicles,
        "repeat_unprocessed": repeat_unprocessed, "enforcement": enforcement,
        "finance": finance, "learning": learning,
    }


@router.get("")
def get_report(db: Db, actor: Stats, start: date | None = None, end: date | None = None,
               region: str = "", type_id: int | None = None, grain: Literal["day", "week", "month", "year"] = "day"):
    return report(db, start, end, region, type_id, grain)


SECTIONS = {
    "trend": "违章趋势", "types": "类型分布", "heat": "路段热度", "vehicles": "车辆违章排行",
    "repeat_unprocessed": "多次未处理车辆", "enforcement": "执法效能", "finance": "财务统计", "learning": "学习教育",
}
COLUMNS = {
    "period": "时段", "cases": "数量", "name": "违章类型", "code": "违法代码", "percent": "占比%",
    "region": "区域", "road": "道路", "longitude": "经度", "latitude": "纬度", "plate_no": "车牌",
    "plate_color": "颜色", "unprocessed": "未处理", "brigade": "大队", "entered": "录入量", "approved": "通过量",
    "disputed": "申诉案件量", "resolved": "结案量", "successful": "成立量", "approval_rate": "通过率%",
    "appeal_rate": "申诉率%", "success_rate": "成立率%", "principal": "罚款", "late_fees": "滞纳金",
    "orders": "支付笔数", "refunded": "退款", "kind": "学习类型", "learners": "人数", "enrolments": "记录数",
    "completed": "完成数", "exams": "考试数", "passes": "通过数", "completion_rate": "完成率%", "pass_rate": "考试通过率%",
}


@router.get("/export/{format_name}")
def export_report(format_name: Literal["pdf", "xlsx"], db: Db, actor: Stats,
                  start: date | None = None, end: date | None = None, region: str = "",
                  type_id: int | None = None, grain: Literal["day", "week", "month", "year"] = "day"):
    result = report(db, start, end, region, type_id, grain)
    sections = []
    for key, name in SECTIONS.items():
        values = result[key] if isinstance(result[key], list) else [result[key]]
        columns = [COLUMNS.get(column, column) for column in values[0]] if values else ["无数据"]
        sections.append((name, [columns, *[list(row.values()) for row in values]]))
    audit(db, actor["id"], "report_export", format_name)
    if format_name == "xlsx":
        return excel([("筛选条件", [["起始日", "结束日", "区域", "类型", "有效违章数"], [start, end, region, type_id, result["total"]]]), *sections], "traffic-report")
    body = [["起始日", start, "结束日", end, "区域", region or "全部", "有效违章数", result["total"]]]
    for name, values in sections:
        body.extend([[name], *values])
    return pdf("交通违章统计报表", body, "traffic-report")
