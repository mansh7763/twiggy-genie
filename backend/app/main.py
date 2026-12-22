from contextlib import asynccontextmanager

from fastapi import FastAPI
from starlette.responses import JSONResponse

from app.api import current_user, router
from app.mcp_server import mcp, mcp_app


class McpAuth:
    """Answer 401 before the MCP layer when the bearer token is missing or wrong."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["path"].rstrip("/") == "/mcp":
            scope = {**scope, "path": "/mcp", "raw_path": b"/mcp"}
            header = dict(scope["headers"]).get(b"authorization", b"").decode("latin-1")
            try:
                await current_user(header)
            except Exception as exc:
                if getattr(exc, "status_code", None) != 401:
                    raise
                response = JSONResponse({"error": exc.detail}, 401, {"WWW-Authenticate": "Bearer"})
                return await response(scope, receive, send)
        await self.app(scope, receive, send)


@asynccontextmanager
async def lifespan(_: FastAPI):
    async with mcp.session_manager.run():
        yield


app = FastAPI(title="Twiggy Commerce API", lifespan=lifespan)
app.include_router(router)
app.mount("/", mcp_app)
app.add_middleware(McpAuth)
