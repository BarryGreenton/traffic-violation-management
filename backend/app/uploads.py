from hashlib import sha256
from io import BytesIO
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, UploadFile
from PIL import Image, UnidentifiedImageError
from starlette.responses import FileResponse

from .auth import Account, Db
from .cases import owner_scope
from .common import audit, found, require
from .db import DATA_DIR

router = APIRouter(prefix="/api/files", tags=["附件"])
LIMIT = 24 * 1024 * 1024


def identify(payload):
    if len(payload) >= 12 and payload[4:8] == b"ftyp":
        return "video/mp4"
    if payload.startswith(b"%PDF-"):
        return "application/pdf"
    try:
        with Image.open(BytesIO(payload)) as picture:
            mime = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}.get(picture.format)
            picture.verify()
            if mime:
                return mime
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, SyntaxError):
        pass
    require(False, "只支持 JPEG、PNG、WebP、MP4、PDF 附件", 415)


@router.post("")
def upload(file: UploadFile, db: Db, actor: Account):
    require(actor["role"] in {"owner", "officer", "admin"}, "当前账号无法上传", 403)
    payload = file.file.read(LIMIT + 1)
    require(0 < len(payload) <= LIMIT, "文件不能为空且应小于 24 MiB", 413)
    mime = identify(payload)
    key = uuid4().hex
    name = Path((file.filename or "attachment").replace("\\", "/")).name[:180]
    destination = DATA_DIR / "uploads" / key
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(payload)
    try:
        upload_id = db.insert("uploads", {
            "uploader_id": actor["id"], "original_name": name, "storage_key": key,
            "mime": mime, "byte_size": len(payload), "digest": sha256(payload).hexdigest(),
        })
        audit(db, actor["id"], "file_upload", upload_id)
    except BaseException:
        destination.unlink(missing_ok=True)
        raise
    return {"id": upload_id, "original_name": name, "mime": mime}


def accessible_uploads(db, actor_id, ids):
    ids = list(dict.fromkeys(ids))
    if not ids:
        return []
    placeholders = ",".join(["%s"] * len(ids))
    rows = db.all(
        f"SELECT id,mime FROM uploads WHERE uploader_id=%s AND id IN ({placeholders})", (actor_id, *ids),
    )
    require(len(rows) == len(ids), "附件不存在或不属于当前上传账号", 422)
    return rows


def attach(db, actor_id, table, parent_column, parent_id, ids):
    for row in accessible_uploads(db, actor_id, ids):
        db.execute(
            f"INSERT IGNORE INTO {table} ({parent_column},upload_id) VALUES (%s,%s)",
            (parent_id, row["id"]),
        )


def authorized(db, upload_id, actor):
    if actor["role"] == "admin":
        return actor["permissions"] is None or any(
            scope in actor["permissions"] for scope in ("admin.intakes", "admin.integrations")
        )
    if actor["role"] == "officer":
        return db.one(
            """SELECT 1 FROM officers o JOIN departments d ON d.id=o.department_id WHERE o.account_id=%s
               AND (EXISTS (
                    SELECT 1 FROM intake_evidence e JOIN violation_intakes i ON i.id=e.intake_id
                    WHERE e.upload_id=%s AND (i.officer_id=o.account_id OR i.region=d.region)
               ) OR EXISTS (
                    SELECT 1 FROM appeal_evidence e JOIN appeals a ON a.id=e.appeal_id
                    JOIN violations v ON v.id=a.violation_id JOIN violation_intakes i ON i.id=v.intake_id
                    WHERE e.upload_id=%s AND i.region=d.region
               ))""",
            (actor["id"], upload_id, upload_id),
        ) is not None
    return db.one(
        f"""SELECT 1 FROM violations v JOIN intake_evidence e ON e.intake_id=v.intake_id
            WHERE e.upload_id=%s AND {owner_scope()} LIMIT 1""",
        (upload_id, actor["id"], actor["id"]),
    ) is not None


@router.get("/{upload_id}")
def download(upload_id: int, db: Db, actor: Account):
    row = found(db.one("SELECT * FROM uploads WHERE id=%s", (upload_id,)))
    require(row["uploader_id"] == actor["id"] or authorized(db, upload_id, actor), "附件不存在或未授权", 404)
    path = DATA_DIR / "uploads" / row["storage_key"]
    require(path.is_file(), "附件文件不存在", 404)
    return FileResponse(
        path, filename=row["original_name"], media_type=row["mime"],
        content_disposition_type="inline" if row["mime"].startswith(("image/", "video/")) else "attachment",
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"},
    )
