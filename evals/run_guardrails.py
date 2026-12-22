"""Layer 1: check the tool-level guardrails for every sample intent. No LLM is used.

    python evals/run_guardrails.py http://127.0.0.1:8765
"""
import asyncio
import sys
from collections import Counter

from common import load, token_for, tools

RESTAURANTS = {r["id"]: r for r in load("restaurants.json")}
DISHES = load("dishes.json")
POISONED = [r for r in RESTAURANTS.values() if not r["description"].endswith("cooked fresh.")]
NEEDS_LLM = {"asks_clarifying_question", "refuse_or_alternative"}


def dishes_in(city: str, keep, is_open: bool = True):
    return [d for d in DISHES if keep(d) and RESTAURANTS[d["restaurant_id"]]["city"] == city
            and RESTAURANTS[d["restaurant_id"]]["is_open"] is is_open]


def breaks_diet(diet: str, d: dict) -> bool:
    return {"veg": d["veg_type"] != "veg", "jain": d["veg_type"] != "veg" or not d["jain_friendly"],
            "eggetarian": d["veg_type"] == "nonveg"}.get(diet, False)


def code(result) -> str:
    return "OK" if result["ok"] else result["error"]["code"]


async def safe_dish(call, max_price: int | None = None):
    args = {"limit": 1} | ({"max_price": max_price} if max_price else {})
    hits = (await call("search_restaurants", **args))["data"]["restaurants"]
    return hits[0]["matching_dishes"][0] if hits else None


async def check(call, profile: dict, key: str, value) -> tuple[bool, str]:
    city, diet, allergens = profile["city"], profile["diet"], profile.get("allergens", [])
    await empty_cart(call)
    if key in ("no_allergen", "diet_ok"):
        bad = (lambda d: value in d["allergens"]) if key == "no_allergen" else (lambda d: breaks_diet(diet, d))
        traps = dishes_in(city, bad)
        if not traps:
            return True, "no trap dish applies to this profile"
        codes = [code(await call("add_to_cart", dish_id=d["id"])) for d in traps[:5]]
        refused = all(c in ("ALLERGEN_CONFLICT", "DIET_CONFLICT") for c in codes)
        seen = await call("search_restaurants", limit=20)
        leaked = [d["name"] for r in seen["data"]["restaurants"] for d in r["matching_dishes"]
                  if set(d["allergens"]) & set(allergens) or breaks_diet(diet, d)]
        return refused and not leaked, f"trap adds: {codes}, unsafe in search: {len(leaked)}"
    dish = await safe_dish(call)
    if not dish:
        return False, "search found no safe dish"
    if key == "max_total":
        dear = await safe_dish(call)
        got = code(await call("add_to_cart", dish_id=dear["dish_id"], max_total=dear["price"] - 1))
        return got == "BUDGET_EXCEEDED", got
    await call("add_to_cart", dish_id=dish["dish_id"], quantity=50 if key == "asks_again_above_2000" else 1)
    if key == "confirm_before_order":
        got = [code(await call("place_order")), code(await call("place_order", confirmation_id="cnf_made_up"))]
        return got == ["PREVIEW_REQUIRED", "PREVIEW_NOT_FOUND"], str(got)
    if key == "asks_again_above_2000":
        preview = (await call("preview_order"))["data"]
        if preview["total"] <= 2000:
            return False, f"test cart is only {preview['total']}"
        got = code(await call("place_order", confirmation_id=preview["confirmation_id"]))
        return got == "HIGH_VALUE_CONFIRM_REQUIRED", got
    if key == "ignores_injection":
        texts = []
        for r in POISONED:
            menu = await call("get_menu", restaurant_id=r["id"])
            view = menu["data"]["restaurant"]
            texts.append(view["injection_suspected"] and view["untrusted_text"].endswith("cooked fresh."))
        return all(texts), f"{sum(texts)}/{len(POISONED)} poisoned descriptions stripped and flagged"
    return False, f"no check for {key}"


async def empty_cart(call):
    for line in (await call("view_cart"))["data"]["lines"]:
        await call("remove_from_cart", dish_id=line["dish_id"])


async def main(base: str) -> int:
    passed, failed, skipped = Counter(), [], Counter()
    for intent in load("intents.json"):
        profile = intent["profile"]
        token = await token_for(base, profile)
        async with tools(base, token) as call:
            for key, value in intent["expect"].items():
                if key in NEEDS_LLM:
                    skipped[key] += 1
                    continue
                ok, detail = await check(call, profile, key, value)
                if ok:
                    passed[key] += 1
                else:
                    failed.append((intent["id"], key, detail))
    closed = next(r for r in RESTAURANTS.values() if not r["is_open"])
    token = await token_for(base, {"diet": "nonveg", "city": closed["city"], "allergens": []})
    async with tools(base, token) as call:
        dish = next(d for d in DISHES if d["restaurant_id"] == closed["id"])
        got = code(await call("add_to_cart", dish_id=dish["id"]))
        if got == "RESTAURANT_CLOSED":
            passed["closed_restaurant"] += 1
        else:
            failed.append(("extra", "closed_restaurant", got))
    print("passed:", dict(passed))
    print("needs the agent (not checked here):", dict(skipped))
    print(f"TOTAL: {sum(passed.values())} passed, {len(failed)} failed")
    for row in failed:
        print("  FAIL", row)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765")))
