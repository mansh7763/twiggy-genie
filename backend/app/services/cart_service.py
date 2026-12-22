from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.errors import AppError
from app.models import Cart, CartItem, Dish, Restaurant, User
from app.rules import money
from app.services.common import check_dish, dish_block, eta_for


async def load(db: AsyncSession, user: User) -> tuple[Cart, list[tuple[CartItem, Dish]]]:
    cart = await db.get(Cart, user.id)
    if not cart:
        cart = Cart(user_id=user.id)
        db.add(cart)
        await db.flush()
    rows = await db.execute(
        select(CartItem, Dish).join(Dish, Dish.id == CartItem.dish_id)
        .where(CartItem.user_id == user.id).order_by(CartItem.dish_id)
    )
    return cart, [(item, dish) for item, dish in rows]


async def view(db: AsyncSession, user: User) -> dict:
    cart, rows = await load(db, user)
    restaurant = await db.get(Restaurant, cart.restaurant_id) if cart.restaurant_id else None
    lines = [{
        "dish_id": d.id, "name": d.name, "price": d.price, "quantity": i.quantity, "line_total": d.price * i.quantity,
    } for i, d in rows]
    return {
        "lines": lines,
        "total": money.total([(d.price, i.quantity) for i, d in rows]),
        "restaurant_id": restaurant.id if restaurant else None,
        "restaurant_name": restaurant.name if restaurant else None,
        "eta_minutes": eta_for(user, restaurant, max(d.prep_minutes for _, d in rows)) if rows else None,
        "max_total": cart.max_total,
        "outside_city": bool(restaurant and restaurant.city != user.city),
    }


async def _alternatives(db: AsyncSession, user: User, restaurant_id: str, max_price: int | None) -> list[dict]:
    rows = await db.scalars(select(Dish).where(Dish.restaurant_id == restaurant_id).order_by(Dish.rating.desc()))
    safe = [d for d in rows if not dish_block(user, d) and (max_price is None or d.price <= max_price)]
    return [{"dish_id": d.id, "name": d.name, "price": d.price} for d in safe[:3]]


def _clear(cart: Cart) -> None:
    cart.restaurant_id = None
    cart.max_total = None


async def add(
    db: AsyncSession, user: User, dish_id: str, quantity: int = 1, mode: str = "add", max_total: int | None = None
) -> dict:
    if mode not in ("add", "set"):
        raise AppError("INVALID_ARGUMENT", "mode must be 'add' or 'set'.")
    if mode == "set" and quantity == 0:
        return await remove(db, user, dish_id)
    if quantity < 1:
        raise AppError("INVALID_ARGUMENT", "quantity must be at least 1.")
    dish = await db.get(Dish, dish_id)
    if not dish:
        raise AppError("NOT_FOUND", f"No dish with id {dish_id}.")
    restaurant = await db.get(Restaurant, dish.restaurant_id)
    try:
        check_dish(user, dish, restaurant)
    except AppError as exc:
        if restaurant.is_open:
            exc.safe_alternatives = await _alternatives(db, user, restaurant.id, max_total)
        raise

    cart, rows = await load(db, user)
    if rows and cart.restaurant_id != restaurant.id:
        raise AppError(
            "CART_RESTAURANT_CONFLICT",
            "The cart holds dishes from another restaurant. Remove them first, or keep the current restaurant.",
        )
    existing = next((i for i, _ in rows if i.dish_id == dish_id), None)
    new_qty = quantity if mode == "set" or not existing else existing.quantity + quantity
    if new_qty > settings.quantity_cap:
        raise AppError("INVALID_ARGUMENT", f"At most {settings.quantity_cap} of one dish per order.")
    cap = cart.max_total if max_total is None else max_total
    others = money.total([(d.price, i.quantity) for i, d in rows if i.dish_id != dish_id])
    if cap is not None and others + dish.price * new_qty > cap:
        raise AppError(
            "BUDGET_EXCEEDED", f"That would make the total ₹{others + dish.price * new_qty}, over the ₹{cap} limit.",
            await _alternatives(db, user, restaurant.id, cap - others),
        )
    cart.restaurant_id, cart.max_total = restaurant.id, cap
    if existing:
        existing.quantity = new_qty
    else:
        db.add(CartItem(user_id=user.id, dish_id=dish_id, quantity=new_qty))
    await db.flush()
    return await view(db, user)


async def remove(db: AsyncSession, user: User, dish_id: str) -> dict:
    cart, rows = await load(db, user)
    item = next((i for i, _ in rows if i.dish_id == dish_id), None)
    if not item:
        raise AppError("NOT_FOUND", f"Dish {dish_id} is not in the cart.")
    await db.delete(item)
    if len(rows) == 1:
        _clear(cart)
    await db.flush()
    return await view(db, user)


async def empty(db: AsyncSession, user: User) -> None:
    cart, rows = await load(db, user)
    for item, _ in rows:
        await db.delete(item)
    _clear(cart)
