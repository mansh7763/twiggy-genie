"""One transaction per call, shared by REST and MCP, with an audit row."""
import logging
import time
from collections.abc import Awaitable, Callable

from app.db import Session
from app.errors import AppError
from app.models import ToolAudit, User

log = logging.getLogger("twiggy")


async def execute(user_id: int, tool: str, fn: Callable[..., Awaitable]) -> dict:
    started = time.perf_counter()
    try:
        async with Session() as db, db.begin():
            data = await fn(db, await db.get(User, user_id))
        result = {"ok": True, "data": data, "error": None}
    except AppError as exc:
        error = {"code": exc.code, "message": exc.message, "safe_alternatives": exc.safe_alternatives}
        result = {"ok": False, "data": None, "error": error}
    outcome = "OK" if result["ok"] else result["error"]["code"]
    latency = int((time.perf_counter() - started) * 1000)
    try:
        async with Session() as db, db.begin():
            db.add(ToolAudit(user_id=user_id, tool=tool, outcome=outcome, latency_ms=latency))
    except Exception:
        log.exception("audit write failed for tool %s", tool)
    return result
