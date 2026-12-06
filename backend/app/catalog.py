from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Query
from pydantic import Field, model_validator

from .auth import Db, role
from .common import Coordinates, Input, audit, found, number, require

router = APIRouter(prefix="/api", tags=["法规、公告、设备和基础数据"])
Catalog = Annotated[dict, role("admin", permission="admin.catalog")]

LAW_KIND = Literal["道路交通安全法", "地方性法规", "部门规章"]
NOTICE_KIND = Literal["新增监控设备公示", "违章高发路段提醒", "交通管制通知", "政策法规变更", "系统维护通知"]
DEVICE_KIND = Literal["电子警察", "卡口", "违停抓拍球机", "测速仪", "行车记录仪接入点"]


class Law(Input):
    law_no: str = Field(max_length=80)
    title: str = Field(max_length=200)
    issuer: str = Field(max_length=150)
    effective_on: date
    kind: LAW_KIND
    scope_text: str = Field(max_length=250)


class Article(Input):
    law_id: int = Field(gt=0)
    article_no: str = Field(max_length=40)
    content: str = Field(max_length=8000)
    fine_rule: str | None = Field(None, max_length=250)
    points_rule: str | None = Field(None, max_length=250)
    interpretation: str | None = Field(None, max_length=8000)
    active: bool = True


class Kind(Input):
    code: str = Field(max_length=30)
    name: str = Field(max_length=100)
    category: Literal["motor", "non_motor", "pedestrian"]
    fine_min: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    fine_max: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    points: int = Field(ge=0, le=12)
    procedure_kind: Literal["simple", "general"]
    article_id: int = Field(gt=0)
    active: bool = True

    @model_validator(mode="after")
    def fine_order(self):
        require(self.fine_min <= self.fine_max, "罚款下限须小于或等于上限", 422)
        return self


class Device(Coordinates):
    device_no: str = Field(max_length=50)
    kind: DEVICE_KIND
    road: str = Field(max_length=150)
    road_position: str | None = Field(None, max_length=100)
    region: str = Field(max_length=100)
    status: Literal["normal", "fault", "maintenance", "disabled"]


class Calibration(Input):
    calibrated_on: date
    next_calibration: date | None = None
    result: str = Field(max_length=200)

    @model_validator(mode="after")
    def ordered(self):
        require(not self.next_calibration or self.next_calibration >= self.calibrated_on, "下次校准日期不能早于本次", 422)
        return self


class Signal(Input):
    road: str = Field(max_length=150)
    road_position: str | None = Field(default=None, max_length=100)
    recorded_at: datetime
    state_text: str = Field(max_length=200)


class Notice(Input):
    title: str = Field(max_length=200)
    kind: NOTICE_KIND
    region: str | None = Field(None, max_length=100)
    vehicle_type: str | None = Field(None, max_length=30)
    body: str = Field(max_length=8000)
    publish_at: datetime
    visible_from: datetime
    expires_at: datetime
    pinned: bool = False

    @model_validator(mode="after")
    def ordered(self):
        require(not any(value.tzinfo for value in (self.publish_at, self.visible_from, self.expires_at)),
                "公告时间请使用本地日期时间", 422)
        require(self.publish_at <= self.expires_at and self.visible_from < self.expires_at,
                "公告失效时间须晚于公示开始时间，且不得早于发布时间", 422)
        return self


@router.get("/public/laws")
def public_laws(db: Db, kind: str = "", keyword: str = "", page: int = Query(default=1, ge=1, le=10000)):
    return db.all(
        """SELECT a.id,l.law_no,l.title,l.issuer,l.effective_on,l.kind,l.scope_text,a.article_no,
                  a.content,a.fine_rule,a.points_rule,a.interpretation
           FROM laws l JOIN law_articles a ON a.law_id=l.id
           WHERE a.active=1 AND l.effective_on<=CURRENT_DATE AND (%s='' OR l.kind=%s)
             AND (%s='' OR CONCAT(l.title,' ',l.law_no,' ',a.article_no,' ',a.content) LIKE %s)
           ORDER BY l.effective_on DESC,a.id LIMIT 30 OFFSET %s""",
        (kind, kind, keyword, f"%{keyword}%", (page - 1) * 30),
    )


@router.get("/public/announcements")
def public_announcements(db: Db, kind: str = "", region: str = "", page: int = Query(default=1, ge=1, le=10000)):
    return db.all(
        """SELECT id,announcement_no,title,kind,region,vehicle_type,body,publish_at,visible_from,expires_at,pinned
           FROM announcements WHERE publish_at<=NOW() AND visible_from<=NOW() AND expires_at>NOW()
           AND (%s='' OR kind=%s) AND (%s='' OR region IS NULL OR region=%s)
           ORDER BY pinned DESC,publish_at DESC LIMIT 30 OFFSET %s""",
        (kind, kind, region, region, (page - 1) * 30),
    )


resources = {
    "laws": ("laws", Law),
    "articles": ("law_articles", Article),
    "types": ("violation_types", Kind),
    "devices": ("devices", Device),
    "announcements": ("announcements", Notice),
    "signals": ("signal_logs", Signal),
}


def resource(name):
    return found(resources.get(name), "该基础数据类型不存在")


@router.get("/admin/catalog/{name}")
def rows(name: str, db: Db, actor: Catalog, page: int = Query(default=1, ge=1, le=10000)):
    table, _ = resource(name)
    return db.all(f"SELECT * FROM {table} ORDER BY id DESC LIMIT 50 OFFSET %s", ((page - 1) * 50,))


def store(db, actor, name, data, row_id=None):
    table, model = resource(name)
    values = model.model_validate(data).model_dump()
    if name == "types" and values["active"]:
        article = found(db.one("SELECT active FROM law_articles WHERE id=%s", (values["article_id"],)), "处罚依据不存在")
        require(article["active"], "启用违章类型须关联有效法规条款", 409)
    if name == "signals":
        require(values["recorded_at"].tzinfo is None, "信号时间须为本地时间", 422)
    if row_id is None:
        if name == "announcements":
            values.update({"announcement_no": number("N"), "author_id": actor["id"]})
        row_id = db.insert(table, values)
        action = "create"
    else:
        found(db.one(f"SELECT id FROM {table} WHERE id=%s FOR UPDATE", (row_id,)))
        db.update(table, values, "id", row_id)
        action = "update"
    audit(db, actor["id"], f"catalog_{action}", f"{name}:{row_id}")
    return {"id": row_id}


@router.post("/admin/catalog/{name}")
def create(name: str, data: dict, db: Db, actor: Catalog):
    return store(db, actor, name, data)


@router.put("/admin/catalog/{name}/{row_id}")
def update(name: str, row_id: int, data: dict, db: Db, actor: Catalog):
    return store(db, actor, name, data, row_id)


@router.get("/admin/devices/{device_id}/calibrations")
def history(device_id: int, db: Db, actor: Catalog):
    return db.all("SELECT * FROM calibrations WHERE device_id=%s ORDER BY calibrated_on DESC,id DESC", (device_id,))


@router.post("/admin/devices/{device_id}/calibrations")
def calibrate(device_id: int, data: Calibration, db: Db, actor: Catalog):
    device = found(db.one("SELECT * FROM devices WHERE id=%s FOR UPDATE", (device_id,)))
    row_id = db.insert("calibrations", {"device_id": device_id, **data.model_dump()})
    if not device["calibrated_on"] or data.calibrated_on >= device["calibrated_on"]:
        db.update("devices", {"calibrated_on": data.calibrated_on, "next_calibration": data.next_calibration}, "id", device_id)
    audit(db, actor["id"], "device_calibration", row_id)
    return {"id": row_id}
