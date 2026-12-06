import os
from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from backend.app.db import ROOT, now
from backend.app.integrations import process_events
from backend.app.main import app
from scripts.demo_media import evidence_image
from scripts.init_db import install

pytestmark = pytest.mark.skipif(
    not os.getenv("DB_NAME", "").endswith("_test"),
    reason="显式设置指向独立数据库的 DB_NAME，名称以 _test 结尾",
)


@pytest.fixture(scope="module")
def client():
    assert os.getenv("INTEGRATION_MODE", "mock") == "mock"
    install(seed=True)
    os.environ["START_WORKER"] = "0"
    with TestClient(app) as service:
        yield service


def result(response, code=200):
    assert response.status_code == code, response.text
    return response.json()


def login(client, who, password="Demo12345"):
    body = result(client.post("/api/login", json={"username": who, "password": password}))
    return {"Authorization": "Bearer " + body["token"]}


def photos(client, user):
    return [
        result(client.post("/api/files", headers=user, files={
            "file": (f"demo-{n}.png", evidence_image(n), "image/png"),
        }))["id"]
        for n in (1, 2)
    ]


def intake_form(evidence, **changes):
    return {
        "type_id": 1, "source": "monitor", "plate_no": "粤A8DE01", "device_id": 1,
        "occurred_at": (now() - timedelta(minutes=10)).isoformat(),
        "road": "示范大道", "road_position": "教学路口", "region": "教学区",
        "longitude": 113.325, "latitude": 23.15, "description": "自动验收的合成抓拍",
        "fine": 100, "points": 2, "upload_ids": evidence, **changes,
    }


def add_intake(client, police, supervisor, admin, payload):
    entry = result(client.post("/api/officer/intakes", headers=police, json=payload))["id"]
    review = {"outcome": "approve", "notes": "验收审核通过"}
    result(client.post(f"/api/admin/intakes/{entry}", headers=admin, json=review), 409)
    result(client.post(f"/api/officer/reviews/{entry}", headers=police, json=review), 403)
    assert result(client.post(f"/api/officer/reviews/{entry}", headers=supervisor, json=review))["status"] == "supervisor_approved"
    return entry, result(client.post(f"/api/admin/intakes/{entry}", headers=admin, json=review))["violation_id"]


def test_guest_and_role_boundaries(client):
    assert result(client.get("/api/health"))["integration_mode"] == "mock"
    assert result(client.get("/api/public/laws", params={"keyword": "演示"}))
    assert not result(client.get("/api/public/laws", params={"keyword": "查询应为空9x9x"}))
    assert result(client.get("/api/public/announcements", params={"kind": "交通管制通知"}))
    result(client.get("/api/owner/violations"), 401)
    owner = login(client, "owner")
    result(client.get("/api/admin/intakes", headers=owner), 403)
    result(client.get("/api/owner/violations/1", headers=login(client, "owner2")), 404)
    assert result(client.get("/api/owner/profile", headers=owner))["license_class"] == "C1"
    assert result(client.post("/api/owner/learning/sync", headers=owner))["total_minutes"] >= 90
    assert len([row for row in result(client.post("/api/owner/learning/sync", headers=owner))["records"]
                if row["external_key"] == "DEMO-DMV-SYNC-01"]) == 1
    fee = result(client.get("/api/owner/violations/3/quote", headers=owner))
    assert Decimal(str(fee["late_fee"])) >= Decimal("9.00")


def test_review_to_payment_to_refund(client):
    police, supervisor, admin = (login(client, who) for who in ("officer", "supervisor", "admin"))
    owner, other = login(client, "owner"), login(client, "owner2")
    outside = login(client, "outside")
    evidence = photos(client, police)
    before = result(client.get("/api/owner/profile", headers=owner))["points"]
    payload = intake_form(evidence)
    result(client.post("/api/officer/intakes", headers=police, json={**payload, "upload_ids": evidence[:1]}), 422)
    _, case = add_intake(client, police, supervisor, admin, payload)
    base = f"/api/owner/violations/{case}"
    assert len(result(client.get(base, headers=owner))["evidence"]) == 2
    assert client.get(f"/api/files/{evidence[0]}", headers=owner).headers["content-type"] == "image/png"
    result(client.get(f"/api/files/{evidence[0]}", headers=other), 404)
    result(client.get(f"/api/files/{evidence[0]}", headers=outside), 404)
    result(client.post(base + "/confirm", headers=owner, json={"signature": "不是车主"}), 400)
    decision = result(client.post(base + "/confirm", headers=owner, json={"signature": "示例车主"}))
    assert decision["decision_no"].startswith("D-")
    result(client.post(base + "/confirm", headers=owner, json={"signature": "示例车主"}), 409)
    assert result(client.get("/api/owner/profile", headers=owner))["points"] == before + 2
    assert Decimal(str(result(client.get(base + "/quote", headers=owner))["amount"])) == Decimal("100.00")
    payment = result(client.post(base + "/pay", headers=owner, json={"method": "unionpay"}))
    repeated = result(client.post(base + "/pay", headers=owner, json={"method": "bank_card"}))
    assert payment["id"] == repeated["id"]
    process_events(limit=100)
    assert client.get(f"/api/owner/payments/{payment['id']}/receipt", headers=owner).content.startswith(b"%PDF")
    assert client.get(base + "/decision", headers=owner).content.startswith(b"%PDF")
    documents = photos(client, owner)
    appeal = result(client.post(base + "/appeals", headers=owner, json={
        "kind": "unclear_image", "reason": "自动验收模拟争议", "upload_ids": documents[:1],
    }))
    appeal_path = f"/api/officer/appeals/{appeal['id']}"
    owner_path = f"/api/owner/appeals/{appeal['id']}"
    result(client.get(appeal_path, headers=outside), 403)
    assert result(client.get(appeal_path, headers=police))["calibrations"]
    result(client.post(appeal_path, headers=police, json={"action": "start", "notes": "已受理"}))
    result(client.post(appeal_path, headers=police, json={"action": "supplement", "notes": "需要补一张图"}))
    result(client.post(owner_path + "/supplement", headers=owner, json={
        "notes": "已补传", "upload_ids": documents[1:],
    }))
    partial = result(client.post(appeal_path, headers=police, json={
        "action": "partial", "notes": "金额及记分调减", "fine": 50, "points": 1,
    }))
    assert partial["refund_no"]
    process_events(limit=100)
    appeal = result(client.get(owner_path, headers=owner))
    assert appeal["status"] == "partial"
    assert Decimal(str(appeal["refunds"][0]["amount"])) == Decimal("50.00")
    assert appeal["refunds"][0]["status"] == "refunded"
    assert result(client.get("/api/owner/profile", headers=owner))["points"] == before + 1
    full = result(client.post(base + "/appeals", headers=owner, json={
        "kind": "unclear_image", "reason": "重新提交完整证据", "upload_ids": documents,
    }))
    result(client.post(f"/api/officer/appeals/{full['id']}", headers=police, json={"action": "accepted", "notes": "完全撤销"}))
    process_events(limit=100)
    case_row = result(client.get(base, headers=owner))
    assert (case_row["status"], case_row["display_status"]) == ("revoked", "appeal_accepted")
    assert result(client.get("/api/owner/profile", headers=owner))["points"] == before


def test_device_pause_return_and_general_window(client):
    police, supervisor, admin = (login(client, who) for who in ("officer", "supervisor", "admin"))
    payload = intake_form(photos(client, police), device_id=2, type_id=2, fine=200, points=6)
    entry = result(client.post("/api/officer/intakes", headers=police, json=payload))["id"]
    review_path = f"/api/officer/reviews/{entry}"
    result(client.post(review_path, headers=supervisor, json={"outcome": "approve", "notes": "设备维护中"}), 409)
    result(client.post(review_path, headers=supervisor, json={"outcome": "return", "notes": "改用正常设备"}))
    payload["device_id"] = 1
    result(client.put(f"/api/officer/intakes/{entry}", headers=police, json=payload))
    approved = {"outcome": "approve", "notes": "重新审核通过"}
    result(client.post(review_path, headers=supervisor, json=approved))
    case = result(client.post(f"/api/admin/intakes/{entry}", headers=admin, json=approved))["violation_id"]
    owner = login(client, "owner")
    result(client.post(f"/api/owner/violations/{case}/confirm", headers=owner, json={"signature": "示例车主"}), 409)
    decision = result(client.post(f"/api/window/violations/{case}/confirm", headers=police, json={"signature": "窗口签名"}))
    result(client.post(f"/api/admin/court/{case}", headers=admin, json={"action": "refer_case", "reason": "课程演示移送"}))
    process_events(limit=100)
    events = result(client.get("/api/admin/integrations", headers=admin))["events"]
    assert any(event["event_key"] == f"court:{case}:refer_case" and event["response_body"]["status"] == "received" for event in events)
    assert result(client.get("/api/window/violations", headers=police, params={"query": decision["decision_no"]}))[0]["id"] == case
    event = result(client.post(f"/api/admin/court/{case}", headers=admin, json={"action": "case_status"}))["event_key"]
    process_events(limit=100)
    events = result(client.get("/api/admin/integrations", headers=admin))["events"]
    assert next(row for row in events if row["event_key"] == event)["response_body"]["status"] == "received"


def test_field_citation_and_actions(client):
    police, supervisor, admin = (login(client, who) for who in ("officer", "supervisor", "admin"))
    video = (ROOT / "demo" / "demo-field.mp4").read_bytes()
    file_id = result(client.post("/api/files", headers=police, files={"file": ("field.mp4", video, "video/mp4")}))["id"]
    payload = intake_form([file_id], source="field", device_id=None, recorder_no="TEST-RECORDER")
    intake = result(client.post("/api/officer/intakes", headers=police, json=payload))["id"]
    base = f"/api/officer/intakes/{intake}"
    citation = result(client.post(base + "/citation", headers=police, json={"signature": "现场签字"}))["citation_no"]
    happened = now().isoformat()
    result(client.post(base + "/actions", headers=police, json={
        "kind": "detain_license", "reason": "教学扣留", "happened_at": happened, "expected_return_at": happened,
    }))
    result(client.post(base + "/actions", headers=police, json={
        "kind": "tow", "reason": "教学拖移", "happened_at": happened,
        "moved_to": "教学北门", "parking_lot": "教学停车场", "notice_channel": "电话",
    }))
    assert client.get(base + "/citation", headers=police).content.startswith(b"%PDF")
    review = {"outcome": "approve", "notes": "验收现场记录"}
    result(client.post(f"/api/officer/reviews/{intake}", headers=supervisor, json=review))
    result(client.post(f"/api/admin/intakes/{intake}", headers=admin, json=review))
    actions = result(client.get(base, headers=police))["field_actions"]
    assert len(actions) == 2 and all(row["recorder_no"] == "TEST-RECORDER" for row in actions)
    rows = result(client.get("/api/owner/violations", headers=login(client, "owner"), params={"decision_no": citation}))
    assert rows[0]["decision_no"] == citation and rows[0]["display_status"] == "awaiting_payment"


def test_admin_import_and_exports(client):
    admin = login(client, "admin")
    payload = intake_form(photos(client, admin))
    del payload["plate_no"]
    del payload["type_id"]
    payload["code"] = "DEMO-PARK"
    answer = result(client.post("/api/admin/imports", headers=admin, json={
        "officer_id": 2, "records": [{**payload, "demo_plate_hint": "粤A8DE01"}, payload],
    }))
    first, second = answer["items"]
    assert first["status"] == "accepted"
    assert second["status"] == "exception"
    assert result(client.put(f"/api/admin/imports/{second['id']}", headers=admin, json={**payload, "plate_no": "粤A8DE01"}))["status"] == "accepted"
    data = result(client.get("/api/admin/reports", headers=admin, params={"grain": "month", "region": "教学区"}))
    assert data["total"] >= 1
    assert data["learning"] and data["heat"]
    assert client.get("/api/admin/reports/export/xlsx", headers=admin).content.startswith(b"PK")
    assert client.get("/api/admin/reports/export/pdf", headers=admin).content.startswith(b"%PDF")
    assert result(client.get("/api/admin/logs", headers=admin, params={"kind": "login"}))
    assert result(client.get("/api/admin/logs", headers=admin, params={"kind": "operation"}))
    assert result(client.post("/api/admin/reminders", headers=admin, json={"body": "自动验收提醒", "overdue_days": 2}))["recipients"] >= 1


def test_binding_cap_account_controls(client):
    admin = login(client, "admin")
    token = uuid4().hex[:6].upper()
    username, identity = "test_" + token, "TEST-" + token
    account = result(client.post("/api/admin/accounts", headers=admin, json={
        "username": username, "password": "TestPassword", "role": "owner",
        "profile": {"full_name": "验收车主", "identity_no": identity},
    }))
    session = login(client, username, "TestPassword")
    first_vehicle = None
    for i in range(6):
        stamp = token.replace("I", "X").replace("O", "Y").replace("Q", "Z")
        vehicle = {
            "plate_no": "粤A" + stamp[-4:] + str(i), "plate_color": "蓝", "vehicle_type": "小型汽车",
            "vin": "D3MA120000" + stamp + str(i), "registered_on": "2025-01-01", "usage_type": "非营运",
            "registered_owner_name": "验收车主", "registered_owner_identity": identity,
        }
        vehicle_id = result(client.post("/api/admin/vehicles", headers=admin, json=vehicle))["id"]
        first_vehicle = first_vehicle or vehicle_id
        result(client.post("/api/owner/vehicles", headers=session, json=vehicle), 200 if i < 5 else 409)
    assert len(result(client.get("/api/owner/vehicles", headers=session))) == 5
    result(client.delete(f"/api/owner/vehicles/{first_vehicle}", headers=session))
    assert len(result(client.get("/api/owner/vehicles", headers=session))) == 4
    base = f"/api/admin/accounts/{account['id']}"
    result(client.patch(base, headers=admin, json={"active": False}))
    result(client.get("/api/me", headers=session), 401)
    result(client.patch(base, headers=admin, json={"active": True, "permissions": []}))
    session = login(client, username, "TestPassword")
    result(client.get("/api/owner/vehicles", headers=session), 403)
    result(client.put(base + "/password", headers=admin, json={"password": "NewPass314"}))
    result(client.get("/api/me", headers=session), 401)
    login(client, username, "NewPass314")
