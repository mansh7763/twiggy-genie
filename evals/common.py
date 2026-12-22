import json
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

DATA = Path(__file__).resolve().parents[1] / "data"


def load(name: str):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


async def token_for(base: str, profile: dict) -> str:
    async with httpx.AsyncClient(base_url=base, timeout=90) as http:
        reply = await http.post("/api/eval/token", json=profile)
        reply.raise_for_status()
        return reply.json()["token"]


@asynccontextmanager
async def tools(base: str, token: str):
    """Yield call(name, **args) -> result dict, over real MCP."""
    async with httpx.AsyncClient(headers={"Authorization": f"Bearer {token}"}, timeout=90) as auth:
        async with streamable_http_client(f"{base}/mcp", http_client=auth) as streams:
            async with ClientSession(streams[0], streams[1]) as session:
                await session.initialize()

                async def call(name, **args):
                    return (await session.call_tool(name, args)).structured_content

                yield call
