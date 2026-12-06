import asyncio
import logging
import os
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from pymysql import IntegrityError, OperationalError
from starlette.staticfiles import StaticFiles

from . import admin, auth, catalog, officer, owner, reports, uploads
from .db import ROOT, transaction
from .integrations import mode, worker

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app):
    task = asyncio.create_task(worker()) if os.getenv("START_WORKER", "1") == "1" else None
    try:
        yield
    finally:
        if task is not None:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task


app = FastAPI(title="交通违章管理系统", version="0.1.0", lifespan=lifespan)

for router in (auth.router, catalog.router, owner.router, officer.router, admin.router, reports.router, uploads.router):
    app.include_router(router)


@app.exception_handler(IntegrityError)
async def invalid_reference(request: Request, error: IntegrityError):
    code = error.args[0]
    return JSONResponse({"detail": "重复的数据或编号" if code == 1062 else "数据和引用约束不满足，请检查输入项"}, status_code=409)


@app.exception_handler(OperationalError)
async def database_error(request: Request, error: OperationalError):
    logger.warning("Database operation failed: %s", error.args[0])
    return JSONResponse({"detail": "数据库操作暂不可用，请检查数据库连接或稍后重试"}, status_code=503)


@app.exception_handler(RequestValidationError)
@app.exception_handler(ValidationError)
async def validation_error(request: Request, error):
    errors = [
        {"loc": item["loc"], "msg": item["msg"]} for item in error.errors()
    ]
    return JSONResponse({"detail": errors}, status_code=422)


@app.get("/api/health")
def health():
    with transaction() as db:
        db.one("SELECT 1 FROM accounts LIMIT 1")
    return {"status": "ok", "integration_mode": mode()}


web = ROOT / "client" / "dist" / "build" / "h5"
if (web / "index.html").is_file():
    app.mount("/", StaticFiles(directory=web, html=True), name="web")
