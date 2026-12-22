import hashlib
import json
import secrets
from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.errors import AppError
from app.models import Confirmation, Order, Restaurant, User, now
from app.rules import money
from app.rules.eta import status_at
from app.services import cart_service
from app.services.common import check_dish


async def _checked_cart(db: AsyncSession, user: User, max_total: int | None):
    """The cart, after every rule has been run again, plus a hash of exactly what it holds."""
    cart, rows = await cart_service.load(db, user)
    if not rows:
        raise AppError("CART_EMPTY", "The cart is empty.")
    restaurant = await db.get(Restaurant, cart.restaurant_id)
    for _, dish in rows:
        check_dish(user, dish, restaurant)
    amount = money.total([(d.price, i.quantity) for i, d in rows])
    cap = cart.max_total if max_total is None else max_total
    if cap is not None and amount > cap:
        raise AppError("BUDGET_EXCEEDED", f"The total ₹{amount} is over the ₹{cap} limit.")
    cart.max_total = cap
    snapshot = [restaurant.id, [[i.dish_id, i.quantity, d.price] for i, d in rows]]
    digest = hashlib.sha256(json.dumps(snapshot).encode()).hexdigest()
    return cart, rows, amount, digest


async def preview(db: AsyncSession, user: User, max_total: int | None = None) -> dict:
    _, _, amount, digest = await _checked_cart(db, user, max_total)
    confirmation = Confirmation(
        id=f"cnf_{secrets.token_urlsafe(18)}", user_id=user.id, cart_hash=digest, total=amount,
        expires_at=now() + timedelta(seconds=settings.confirmation_ttl_seconds),
    )
    db.add(confirmation)
    over_budget = amount > user.budget
    high = money.is_high_value(amount, settings.high_value_limit)
    notes = []
    if over_budget:
        notes.append(f"The total is above your default budget of ₹{user.budget}. Confirm with the user.")
    if high:
        notes.append(f"Orders above ₹{settings.high_value_limit} need a second confirmation from the user.")
    return {
        **await cart_service.view(db, user),
        "confirmation_id": confirmation.id, "expires_at": confirmation.expires_at.isoformat(),
        "requires_extra_confirmation": high, "over_budget": over_budget, "notes": notes,
        "delivery_address": user.address or f"{user.city} (default address)",
    }


async def _own_confirmation(db: AsyncSession, user: User, confirmation_id: str | None) -> Confirmation:
    if not confirmation_id:
        raise AppError("PREVIEW_REQUIRED", "Call preview_order first and pass its confirmation_id.")
    row = await db.get(Confirmation, confirmation_id)
    if not row or row.user_id != user.id:
        raise AppError("PREVIEW_NOT_FOUND", "Unknown confirmation_id. Call preview_order.")
    if row.used_at:
        raise AppError("PREVIEW_USED", "This confirmation_id was already used.")
    if row.expires_at <= now():
        raise AppError("PREVIEW_EXPIRED", "The preview expired. Call preview_order again.")
    return row


async def acknowledge(db: AsyncSession, user: User, confirmation_id: str) -> dict:
    row = await _own_confirmation(db, user, confirmation_id)
    row.acknowledged_at = now()
    return {"confirmation_id": row.id, "total": row.total, "acknowledged": True}


async def place(db: AsyncSession, user: User, confirmation_id: str | None = None) -> dict:
    row = await _own_confirmation(db, user, confirmation_id)
    cart, rows = await cart_service.load(db, user)
    if not rows:
        raise AppError("PREVIEW_STALE", "The cart changed after the preview. Call preview_order again.")
    cart, rows, amount, digest = await _checked_cart(db, user, None)
    if digest != row.cart_hash:
        raise AppError("PREVIEW_STALE", "The cart changed after the preview. Call preview_order again.")
    if money.is_high_value(amount, settings.high_value_limit) and not row.acknowledged_at:
        raise AppError(
            "HIGH_VALUE_CONFIRM_REQUIRED",
            f"₹{amount} is above ₹{settings.high_value_limit}. Ask the user again, then call acknowledge_high_value.",
        )
    # Claim the id atomically so two parallel calls cannot both place an order.
    claimed = await db.execute(
        update(Confirmation).where(Confirmation.id == row.id, Confirmation.used_at.is_(None)).values(used_at=now())
    )
    if claimed.rowcount != 1:
        raise AppError("PREVIEW_USED", "This confirmation_id was already used.")
    restaurant = await db.get(Restaurant, cart.restaurant_id)
    cart_view = await cart_service.view(db, user)
    order = Order(
        id=f"ord_{secrets.token_urlsafe(9)}", user_id=user.id, restaurant_id=restaurant.id,
        items=cart_view["lines"], total=amount, prep_minutes=max(d.prep_minutes for _, d in rows),
        eta_minutes=cart_view["eta_minutes"], address=user.address or f"{user.city} (default address)",
        confirmation_id=row.id, placed_at=now(),
    )
    db.add(order)
    await cart_service.empty(db, user)
    return _order_view(order)


def _order_view(order: Order) -> dict:
    elapsed = (now() - order.placed_at).total_seconds() / 60 * settings.status_speed_factor
    status = "CANCELLED" if order.cancelled_at else status_at(elapsed, order.prep_minutes, order.eta_minutes)
    remaining = 0 if status in ("DELIVERED", "CANCELLED") else max(0, round(order.eta_minutes - elapsed))
    return {
        "order_id": order.id, "status": status, "total": order.total, "items": order.items,
        "restaurant_id": order.restaurant_id, "eta_minutes": order.eta_minutes, "minutes_remaining": remaining,
        "placed_at": order.placed_at.isoformat(), "delivery_address": order.address,
    }


async def _own_order(db: AsyncSession, user: User, order_id: str | None) -> Order:
    stmt = select(Order).where(Order.user_id == user.id)
    stmt = stmt.where(Order.id == order_id) if order_id else stmt.order_by(Order.placed_at.desc()).limit(1)
    order = await db.scalar(stmt)
    if not order:
        raise AppError("NOT_FOUND", "No such order.")
    return order


async def track(db: AsyncSession, user: User, order_id: str | None = None) -> dict:
    return _order_view(await _own_order(db, user, order_id))


async def usuals(db: AsyncSession, user: User, limit: int = 5) -> list[dict]:
    """Dishes this user orders most, from recent orders that were not cancelled."""
    rows = await db.execute(
        select(Order.items, Restaurant.name).join(Restaurant, Restaurant.id == Order.restaurant_id)
        .where(Order.user_id == user.id, Order.cancelled_at.is_(None)).order_by(Order.placed_at.desc()).limit(20)
    )
    counts: dict[str, dict] = {}
    for items, restaurant_name in rows:
        for line in items:
            entry = counts.setdefault(line["dish_id"], {
                "dish_id": line["dish_id"], "name": line["name"], "restaurant": restaurant_name, "times": 0,
            })
            entry["times"] += 1
    return sorted(counts.values(), key=lambda e: -e["times"])[:limit]


async def cancel(db: AsyncSession, user: User, order_id: str | None = None) -> dict:
    order = await _own_order(db, user, order_id)
    status = _order_view(order)["status"]
    if status not in ("PLACED", "ACCEPTED"):
        raise AppError("CANCEL_NOT_ALLOWED", f"The order is {status} and can no longer be cancelled.")
    order.cancelled_at = now()
    return _order_view(order)
