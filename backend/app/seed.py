"""Create tables and load the dataset. Safe to run again."""
import asyncio
import json

from sqlalchemy import func, insert, select

from app.config import settings
from app.db import Session, engine
from app.models import Base, Dish, Restaurant
from app.rules.allergens import KEYS


def load(name: str) -> list[dict]:
    return json.loads((settings.data_dir / name).read_text(encoding="utf-8"))


async def seed() -> None:
    restaurants, dishes = load("restaurants.json"), load("dishes.json")
    unknown = {a for d in dishes for a in d["allergens"]} - set(KEYS)
    veg_types = {d["veg_type"] for d in dishes} - {"veg", "egg", "nonveg"}
    if unknown or veg_types:
        raise SystemExit(f"unmapped values in dataset: allergens={unknown} veg_type={veg_types}")
    if not all(isinstance(r["is_open"], bool) for r in restaurants):
        raise SystemExit("is_open must be a boolean")

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with Session() as db, db.begin():
        have = await db.scalar(select(func.count()).select_from(Dish))
        if have == 0:
            # Bulk insert: one round trip per row is far too slow against a remote database.
            await db.execute(insert(Restaurant), restaurants)
            await db.execute(insert(Dish), dishes)
        elif have != len(dishes):
            for row in restaurants:
                await db.merge(Restaurant(**row))
            await db.flush()
            for row in dishes:
                await db.merge(Dish(**row))
    closed = sum(not r["is_open"] for r in restaurants)
    print(f"seeded: {len(restaurants)} restaurants ({closed} closed), {len(dishes)} dishes")


if __name__ == "__main__":
    asyncio.run(seed())
