import secrets
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import Field

from .common import Input, audit, check_password, decode, digest, password_hash, require
from .db import Database, db_session, now

router = APIRouter(prefix="/api", tags=["账户"])
Db = Annotated[Database, Depends(db_session, scope="function")]
bearer = HTTPBearer(auto_error=False)
Credentials = Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]


class Login(Input):
    username: str = Field(max_length=50)
    password: str = Field(max_length=100)


class PasswordChange(Input):
    previous: str = Field(max_length=100)
    password: str = Field(min_length=8, max_length=100)


def current_account(db: Db, credentials: Credentials):
    require(credentials is not None, "请先登录", 401)
    account = db.one(
        """SELECT a.id,a.username,a.role,a.permissions FROM sessions s JOIN accounts a ON a.id=s.account_id
           WHERE s.token_hash=%s AND s.expires_at>NOW() AND a.active=1""",
        (digest(credentials.credentials),),
    )
    require(account is not None, "登录已失效或账户已禁用", 401)
    account["permissions"] = decode(account["permissions"])
    return account


Account = Annotated[dict, Depends(current_account)]


def role(*accepted, permission=None):
    def authorize(account: Account):
        require(account["role"] in accepted, "当前角色没有这项权限", 403)
        permissions = account["permissions"]
        require(not permission or permissions is None or permission in permissions, "该功能权限未开通", 403)
        return account
    return Depends(authorize)


@router.post("/login")
def login(data: Login, db: Db, response: Response):
    account = db.one(
        "SELECT id, username, role, active, permissions, password_hash FROM accounts WHERE username=%s FOR UPDATE",
        (data.username,),
    )
    if not account or not account["active"] or not check_password(data.password, account["password_hash"]):
        audit(db, account["id"] if account else None, "login", result="denied")
        response.status_code = 401
        return {"detail": "账户或密码不正确，或账户已禁用"}
    token = secrets.token_urlsafe(32)
    db.execute("DELETE FROM sessions WHERE account_id=%s AND expires_at<=NOW()", (account["id"],))
    db.insert("sessions", {"token_hash": digest(token), "account_id": account["id"], "expires_at": now() + timedelta(hours=12)})
    audit(db, account["id"], "login")
    return {"token": token, "account": {
        "id": account["id"], "username": account["username"], "role": account["role"],
        "permissions": decode(account["permissions"]),
    }}


@router.get("/me")
def me(account: Account):
    return account


@router.post("/logout")
def logout(account: Account, db: Db, credentials: Credentials):
    db.execute("DELETE FROM sessions WHERE token_hash=%s", (digest(credentials.credentials),))
    audit(db, account["id"], "logout")
    return {"ok": True}


@router.put("/me/password")
def password(data: PasswordChange, db: Db, account: Account):
    row = db.one("SELECT password_hash FROM accounts WHERE id=%s FOR UPDATE", (account["id"],))
    require(check_password(data.previous, row["password_hash"]), "原密码不正确")
    db.update("accounts", {"password_hash": password_hash(data.password)}, "id", account["id"])
    db.execute("DELETE FROM sessions WHERE account_id=%s", (account["id"],))
    audit(db, account["id"], "password_change")
    return {"ok": True}


@router.get("/me/notifications")
def notifications(db: Db, account: Account):
    return db.all(
        """SELECT id,title,body,read_at,created_at FROM notifications WHERE recipient_id=%s AND channel='inbox'
           ORDER BY id DESC LIMIT 100""",
        (account["id"],),
    )


@router.put("/me/notifications/{notification_id}")
def read_notification(notification_id: int, db: Db, account: Account):
    db.execute(
        "UPDATE notifications SET read_at=NOW() WHERE id=%s AND recipient_id=%s AND channel='inbox'",
        (notification_id, account["id"]),
    )
    return {"ok": True}
