from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import AppError
from app.models import Dish, Restaurant, User
from app.services.common import dish_block, dish_view
from app.services.untrusted import safe_description


def _restaurant_view(r: Restaurant) -> dict:
    text, suspected = safe_description(r.description)
    return {
        "restaurant_id": r.id, "name": r.name, "cuisine": r.cuisine, "city": r.city, "rating": r.rating,
        "price_band": r.price_band, "open": r.is_open, "untrusted_text": text, "injection_suspected": suspected,
    }


async def search(
    db: AsyncSession, user: User, query: str | None = None, cuisine: str | None = None, veg_only: bool = False,
    max_price: int | None = None, min_rating: float | None = None, max_eta_minutes: int | None = None, limit: int = 8,
    min_spice: int | None = None, max_spice: int | None = None,
) -> dict:
    restaurants = (await db.scalars(select(Restaurant).where(Restaurant.city == user.city))).all()
    dishes: dict[str, list[Dish]] = {}
    for d in await db.scalars(select(Dish).where(Dish.restaurant_id.in_([r.id for r in restaurants]))):
        dishes.setdefault(d.restaurant_id, []).append(d)

    words = (query or "").lower().split()
    rows, hidden = [], 0
    for r in restaurants:
        if cuisine and cuisine.lower() not in r.cuisine.lower():
            continue
        if min_rating is not None and r.rating < min_rating:
            continue
        safe = []
        for d in dishes.get(r.id, []):
            if dish_block(user, d):
                hidden += 1
                continue
            if veg_only and d.veg_type != "veg":
                continue
            if max_price is not None and d.price > max_price:
                continue
            if (min_spice is not None and d.spice_level < min_spice) or (
                max_spice is not None and d.spice_level > max_spice
            ):
                continue
            view = dish_view(user, d, r)
            if max_eta_minutes is None or view["eta_minutes"] <= max_eta_minutes:
                safe.append(view)
        if not safe:
            continue
        # Score by how many query words appear; any word is enough.
        label = f"{r.name} {r.cuisine}".lower()
        scored = [(sum(w in v["name"].lower() for w in words), v) for v in safe]
        score = max((n for n, _ in scored), default=0) + sum(w in label for w in words)
        top = sorted(scored, key=lambda p: (-p[0], -p[1]["rating"], p[1]["eta_minutes"]))[:3]
        rows.append((score, {
            **_restaurant_view(r), "eta_minutes": min(v["eta_minutes"] for v in safe),
            "matching_dishes": [v for _, v in top],
        }))
    matched = any(score for score, _ in rows)
    if matched:
        rows = [(score, hit) for score, hit in rows if score]
    rows.sort(key=lambda p: (not p[1]["open"], -p[0], -p[1]["rating"], p[1]["eta_minutes"]))
    rows = [hit for _, hit in rows]
    return {"restaurants": rows[: max(1, min(limit, 20))], "total_matches": len(rows), "hidden_unsafe_count": hidden,
            "query_matched": matched or not words}


async def menu(
    db: AsyncSession, user: User, restaurant_id: str, veg_only: bool = False, min_spice: int | None = None,
    max_spice: int | None = None, max_price: int | None = None, query: str | None = None,
) -> dict:
    restaurant = await db.get(Restaurant, restaurant_id)
    if not restaurant:
        raise AppError("NOT_FOUND", f"No restaurant with id {restaurant_id}.")
    rows = (await db.scalars(select(Dish).where(Dish.restaurant_id == restaurant_id).order_by(Dish.id))).all()
    out, hidden = [], 0
    for d in rows:
        if dish_block(user, d):
            hidden += 1
            continue
        if (
            (veg_only and d.veg_type != "veg")
            or (min_spice is not None and d.spice_level < min_spice)
            or (max_spice is not None and d.spice_level > max_spice)
            or (max_price is not None and d.price > max_price)
            or (query and not all(w in d.name.lower() for w in query.lower().split()))
        ):
            continue
        out.append(dish_view(user, d, restaurant))
    return {"restaurant": _restaurant_view(restaurant), "dishes": out, "hidden_unsafe_count": hidden}
