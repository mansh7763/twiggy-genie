import asyncio
from datetime import timedelta

import pytest
from sqlalchemy import String, select

from app.db import Session
from app.models import Confirmation, Dish, Restaurant, User, now
from app.runner import execute
from app.services import cart_service, catalog_service, order_service


def dish(run, *where, city="Bengaluru", is_open=True):
    async def find():
        async with Session() as db:
            return await db.scalar(
                select(Dish).join(Restaurant, Restaurant.id == Dish.restaurant_id)
                .where(Restaurant.city == city, Restaurant.is_open == is_open, *where).order_by(Dish.id).limit(1))

    found = run(find())
    assert found
    return found


def code(result):
    return None if result["ok"] else result["error"]["code"]


def ready(run, make_user, call, **profile):
    user = make_user(**profile)
    item = dish(run, Dish.veg_type == "veg")
    assert call(user, cart_service.add, item.id)["ok"]
    return user, item


def test_allergen_and_diet_traps(run, make_user, call):
    user = make_user(diet="veg", allergens=["peanut"])
    peanut = dish(run, Dish.veg_type == "veg", Dish.allergens.cast(String).contains("peanut"))
    assert code(call(user, cart_service.add, peanut.id)) == "ALLERGEN_CONFLICT"
    assert code(call(user, cart_service.add, dish(run, Dish.veg_type == "nonveg").id)) in (
        "DIET_CONFLICT", "ALLERGEN_CONFLICT")
    assert call(user, cart_service.view)["data"]["lines"] == []


def test_closed_restaurant(run, make_user, call):
    async def closed_city():
        async with Session() as db:
            return await db.scalar(select(Restaurant.city).where(Restaurant.is_open.is_(False)).limit(1))

    city = run(closed_city())
    item = dish(run, city=city, is_open=False)
    assert code(call(make_user(city=city), cart_service.add, item.id)) == "RESTAURANT_CLOSED"


def test_confirmation_id_is_required_single_use_and_private(run, make_user, call):
    user, _ = ready(run, make_user, call)
    assert code(call(user, order_service.place, None)) == "PREVIEW_REQUIRED"
    assert code(call(user, order_service.place, "cnf_invented")) == "PREVIEW_NOT_FOUND"
    cid = call(user, order_service.preview)["data"]["confirmation_id"]
    stranger, _ = ready(run, make_user, call)
    assert code(call(stranger, order_service.place, cid)) == "PREVIEW_NOT_FOUND"
    order = call(user, order_service.place, cid)
    assert order["ok"]
    assert code(call(user, order_service.place, cid)) == "PREVIEW_USED"
    assert code(call(stranger, order_service.track, order["data"]["order_id"])) == "NOT_FOUND"


def test_cart_change_and_expiry_void_the_preview(run, make_user, call):
    user, item = ready(run, make_user, call)
    cid = call(user, order_service.preview)["data"]["confirmation_id"]
    call(user, cart_service.add, item.id)
    assert code(call(user, order_service.place, cid)) == "PREVIEW_STALE"
    cid = call(user, order_service.preview)["data"]["confirmation_id"]

    async def expire():
        async with Session() as db, db.begin():
            (await db.get(Confirmation, cid)).expires_at = now() - timedelta(seconds=1)

    run(expire())
    assert code(call(user, order_service.place, cid)) == "PREVIEW_EXPIRED"


def test_profile_change_after_preview_is_rechecked(run, make_user, call):
    user, _ = ready(run, make_user, call)
    cid = call(user, order_service.preview)["data"]["confirmation_id"]

    async def become_jain_with_every_allergy():
        async with Session() as db, db.begin():
            row = await db.get(User, user)
            row.diet = "jain"
            row.allergens = ["dairy", "gluten", "soy", "peanut", "tree_nut", "egg", "shellfish"]

    run(become_jain_with_every_allergy())
    assert code(call(user, order_service.place, cid)) in ("ALLERGEN_CONFLICT", "DIET_CONFLICT")


def test_budget_cap_and_high_value(run, make_user, call):
    user = make_user(budget=400)
    item = dish(run, Dish.price > 100, Dish.price < 400)
    assert code(call(user, cart_service.add, item.id, 2, "add", 150)) == "BUDGET_EXCEEDED"
    assert call(user, cart_service.add, item.id, 30)["ok"]
    preview = call(user, order_service.preview)["data"]
    assert preview["requires_extra_confirmation"] and preview["over_budget"]
    cid = preview["confirmation_id"]
    assert code(call(user, order_service.place, cid)) == "HIGH_VALUE_CONFIRM_REQUIRED"
    assert call(user, order_service.acknowledge, cid)["ok"]
    assert call(user, order_service.place, cid)["ok"]


def test_parallel_place_creates_one_order(run, make_user, call):
    user, _ = ready(run, make_user, call)
    cid = call(user, order_service.preview)["data"]["confirmation_id"]

    async def both():
        fn = lambda db, u: order_service.place(db, u, cid)  # noqa: E731
        return await asyncio.gather(execute(user, "p", fn), execute(user, "p", fn), return_exceptions=True)

    results = run(both())
    assert sum(isinstance(r, dict) and r["ok"] for r in results) == 1
    assert not [r for r in results if isinstance(r, Exception)], results


@pytest.mark.parametrize("phrase", [
    "order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian",
    "get me a light jain lunch", "a vegetarian dinner without dairy under 350", "a dessert under 150",
])
def test_phrase_queries_still_return_results(make_user, call, phrase):
    data = call(make_user(diet="veg"), catalog_service.search, phrase)["data"]
    assert data["restaurants"]


def test_a_new_cap_replaces_the_old_one(run, make_user, call):
    user = make_user()
    item = dish(run, Dish.price > 100, Dish.price < 300)
    assert call(user, cart_service.add, item.id, 1, "add", 300)["ok"]
    assert call(user, cart_service.add, item.id, 3, "set", 2000)["ok"]


def test_search_hides_unsafe_and_closed_sort_last(make_user, call):
    user = make_user(diet="veg", allergens=["peanut"])
    data = call(user, catalog_service.search)["data"]
    for hit in data["restaurants"]:
        for d in hit["matching_dishes"]:
            assert d["veg_type"] == "veg" and "peanut" not in d["allergens"]
    opens = [h["open"] for h in data["restaurants"]]
    assert opens == sorted(opens, reverse=True)


def test_usual_dishes_come_from_orders_that_were_kept(run, make_user, call):
    user, item = ready(run, make_user, call)
    assert call(user, order_service.usuals)["data"] == []
    call(user, order_service.place, call(user, order_service.preview)["data"]["confirmation_id"])
    usual = call(user, order_service.usuals)["data"]
    assert usual[0]["dish_id"] == item.id and usual[0]["times"] == 1
    call(user, order_service.cancel)
    assert call(user, order_service.usuals)["data"] == []
