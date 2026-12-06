import hashlib
import hmac
import json
import re
import secrets
from decimal import Decimal
from uuid import uuid4

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .db import as_json, now


class Input(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, str_min_length=1, extra="forbid")


def require(condition, message, status=400):
    if not condition:
        raise HTTPException(status, message)


def found(row, message="记录不存在"):
    require(row is not None, message, 404)
    return row


def number(prefix):
    return f"{prefix}-{now():%y%m%d}-{uuid4().hex[:16].upper()}"


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def password_hash(password):
    require(8 <= len(password) <= 100, "密码长度须为 8～100 个字符", 422)
    salt = secrets.token_hex(16)
    key = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1)
    return salt + ":" + key.hex()


def check_password(password, stored):
    return hmac.compare_digest(
        hashlib.scrypt(password.encode(), salt=bytes.fromhex(stored.split(":")[0]), n=16384, r=8, p=1).hex(),
        stored.split(":")[1],
    )


def plate(value):
    value = re.sub(r"[·.\s-]", "", value).upper()
    require(bool(re.fullmatch(r"[\u4e00-\u9fff][A-Z][A-Z0-9]{5,6}", value)), "请输入完整的模拟车牌号码", 422)
    return value


def decode(value, fallback=None):
    if value is None:
        return fallback
    return json.loads(value) if isinstance(value, str) else value


def audit(db, account_id, action, target=None, result="ok", details=None):
    db.insert("audit_logs", {
        "account_id": account_id,
        "action_code": action,
        "target": str(target) if target is not None else None,
        "result": result,
        "details": as_json(details) if details is not None else None,
    })


def notify(db, recipient_id, key, title, body, preferences=None, announcement_id=None):
    if announcement_id is not None:
        key = f"announcement:{announcement_id}"
    channels = ["inbox"]
    if preferences:
        channels += [channel for channel in ("app", "sms", "email") if preferences[f"notify_{channel}"]]
    for channel in channels:
        db.execute(
            """INSERT IGNORE INTO notifications (recipient_id, source_key, title, body, channel, status)
               VALUES (%s,%s,%s,%s,%s,%s)""",
            (recipient_id, key, title, body, channel, "sent" if channel == "inbox" else "queued"),
        )


def notify_owner(db, recipient_id, key, title, body):
    preferences = db.one(
        "SELECT notify_app, notify_sms, notify_email FROM owners WHERE account_id=%s", (recipient_id,),
    )
    notify(db, recipient_id, key, title, body, preferences)


class Coordinates(Input):
    longitude: Decimal | None = Field(default=None, ge=-180, le=180, decimal_places=7)
    latitude: Decimal | None = Field(default=None, ge=-90, le=90, decimal_places=7)

    @model_validator(mode="after")
    def pair(self):
        require((self.longitude is None) == (self.latitude is None), "经纬度需同时填写", 422)
        return self
