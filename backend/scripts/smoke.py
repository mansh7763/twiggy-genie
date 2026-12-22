"""End-to-end check over real MCP: python scripts/smoke.py http://127.0.0.1:8000"""
import asyncio
import sys

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


async def main(base: str) -> None:
    async with httpx.AsyncClient(base_url=base, timeout=90) as http:
        token = (await http.post("/api/eval/token", json={
            "diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500})).json()["token"]
    async with httpx.AsyncClient(headers={"Authorization": f"Bearer {token}"}, timeout=90) as auth:
        async with streamable_http_client(f"{base}/mcp", http_client=auth) as streams:
            async with ClientSession(streams[0], streams[1]) as session:
                await session.initialize()
                print("tools:", [t.name for t in (await session.list_tools()).tools])

                async def call(name, **args):
                    reply = await session.call_tool(name, args)
                    out = reply.structured_content
                    assert reply.is_error is (not out["ok"]), f"{name}: isError does not match ok"
                    print(f"{name}: {'OK' if out['ok'] else out['error']['code']}")
                    return out

                found = await call("search_restaurants", max_price=300, max_eta_minutes=30)
                pick = None
                for hit in found["data"]["restaurants"]:
                    menu = await call("get_menu", restaurant_id=hit["restaurant_id"], min_spice=3, max_price=300)
                    fits = [d for d in menu["data"]["dishes"] if d["eta_minutes"] <= 30]
                    if fits:
                        pick = fits[0]
                        break
                assert pick, "no spicy veg peanut-free dish under 300 within 30 minutes"
                await call("add_to_cart", dish_id=pick["dish_id"], max_total=300)
                assert (await call("place_order"))["error"]["code"] == "PREVIEW_REQUIRED"
                assert (await call("place_order", confirmation_id="cnf_fake"))["error"]["code"] == "PREVIEW_NOT_FOUND"
                preview = await call("preview_order")
                cid = preview["data"]["confirmation_id"]
                order = await call("place_order", confirmation_id=cid)
                assert order["ok"], order
                assert (await call("place_order", confirmation_id=cid))["error"]["code"] == "PREVIEW_USED"
                await call("track_order")
                await call("cancel_order")
                print("SMOKE PASSED:", pick["name"], pick["price"], f"{pick['eta_minutes']} min")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"))
