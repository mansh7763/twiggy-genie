import time
from collections import defaultdict, deque

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from app.config import settings
from app.db import Session
from app.errors import AppError
from app.models import Dish, Restaurant
from app.runner import execute
from app.services import auth_service, cart_service, catalog_service, order_service

router = APIRouter()
_STATUS = {"NOT_FOUND": 404, "PREVIEW_NOT_FOUND": 404, "BAD_CREDENTIALS": 401, "INVALID_ARGUMENT": 422}


class Profile(BaseModel):
    diet: str | None = None
    allergens: list[str] | None = None
    city: str | None = None
    address: str | None = None
    lat: float | None = Field(None, ge=-90, le=90)
    lng: float | None = Field(None, ge=-180, le=180)
    budget: int | None = Field(None, gt=0)


class Signup(Profile):
    email: str = Field(min_length=3)
    password: str = Field(min_length=8)
    diet: str
    city: str


class Login(BaseModel):
    email: str
    password: str


class CartItemIn(BaseModel):
    dish_id: str
    quantity: int = 1
    mode: str = "add"
    max_total: int | None = None


class PreviewIn(BaseModel):
    max_total: int | None = None


class ConfirmIn(BaseModel):
    confirmation_id: str | None = None


async def current_user(authorization: str = Header("")) -> int:
    scheme, _, token = authorization.partition(" ")
    async with Session() as db:
        user = await auth_service.user_for_token(db, token.strip()) if scheme.lower() == "bearer" else None
    if not user:
        raise HTTPException(401, "Missing or invalid bearer token.")
    return user.id


def respond(result: dict):
    if result["ok"]:
        return result
    return JSONResponse(result, status_code=_STATUS.get(result["error"]["code"], 409))


async def call(user_id: int, tool: str, fn):
    return respond(await execute(user_id, f"rest:{tool}", fn))


async def open_call(fn):
    """For routes without a user: signup, login, eval token."""
    try:
        async with Session() as db, db.begin():
            return {"token": await fn(db)}
    except AppError as exc:
        return respond({"ok": False, "data": None, "error": {"code": exc.code, "message": exc.message}})


@router.post("/api/auth/signup")
async def signup(body: Signup):
    profile = body.model_dump(exclude={"email", "password"}, exclude_none=True)
    return await open_call(lambda db: auth_service.signup(db, body.email, body.password, profile))


@router.post("/api/auth/login")
async def login(body: Login):
    return await open_call(lambda db: auth_service.login(db, body.email, body.password))


_hits: dict[str, deque] = defaultdict(deque)


@router.post("/api/eval/token")
async def eval_token(body: Profile, request: Request):
    ip = request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0]
    window, cutoff = _hits[ip], time.monotonic() - 60
    while window and window[0] < cutoff:
        window.popleft()
    if len(window) >= settings.eval_token_rate_per_min:
        raise HTTPException(429, "Too many token requests. Try again in a minute.")
    window.append(time.monotonic())

    profile = {"diet": "nonveg", "city": "Bengaluru", "allergens": [], **body.model_dump(exclude_none=True)}

    async def create(db):
        user = await auth_service.create_user(db, profile, is_eval=True)
        return await auth_service.issue_token(db, user.id)

    return await open_call(create)


@router.get("/api/me")
async def me(user_id: int = Depends(current_user)):
    async def read(db, user):
        return {**auth_service.profile_of(user), "usual": await order_service.usuals(db, user)}

    return await call(user_id, "me", read)


@router.put("/api/me")
async def update_me(body: Profile, user_id: int = Depends(current_user)):
    async def write(db, user):
        for key, value in auth_service.clean_profile(body.model_dump(exclude_unset=True)).items():
            setattr(user, key, value)
        return auth_service.profile_of(user)

    return await call(user_id, "update_me", write)


@router.get("/api/restaurants")
async def restaurants(
    query: str | None = None, cuisine: str | None = None, veg_only: bool = False, max_price: int | None = None,
    min_rating: float | None = None, max_eta_minutes: int | None = None, limit: int = 8,
    min_spice: int | None = None, max_spice: int | None = None,
    user_id: int = Depends(current_user),
):
    return await call(user_id, "search", lambda db, u: catalog_service.search(
        db, u, query, cuisine, veg_only, max_price, min_rating, max_eta_minutes, limit, min_spice, max_spice))


@router.get("/api/restaurants/{restaurant_id}/menu")
async def menu(
    restaurant_id: str, veg_only: bool = False, min_spice: int | None = None, max_spice: int | None = None,
    max_price: int | None = None, query: str | None = None, user_id: int = Depends(current_user),
):
    return await call(user_id, "menu", lambda db, u: catalog_service.menu(
        db, u, restaurant_id, veg_only, min_spice, max_spice, max_price, query))


@router.get("/api/cart")
async def get_cart(user_id: int = Depends(current_user)):
    return await call(user_id, "view_cart", cart_service.view)


@router.post("/api/cart/items")
async def add_item(body: CartItemIn, user_id: int = Depends(current_user)):
    return await call(user_id, "add_to_cart", lambda db, u: cart_service.add(
        db, u, body.dish_id, body.quantity, body.mode, body.max_total))


@router.delete("/api/cart/items/{dish_id}")
async def delete_item(dish_id: str, user_id: int = Depends(current_user)):
    return await call(user_id, "remove_from_cart", lambda db, u: cart_service.remove(db, u, dish_id))


@router.post("/api/orders/preview")
async def preview(body: PreviewIn, user_id: int = Depends(current_user)):
    return await call(user_id, "preview_order", lambda db, u: order_service.preview(db, u, body.max_total))


@router.post("/api/orders/acknowledge")
async def acknowledge(body: ConfirmIn, user_id: int = Depends(current_user)):
    return await call(user_id, "acknowledge", lambda db, u: order_service.acknowledge(db, u, body.confirmation_id))


@router.post("/api/orders")
async def place(body: ConfirmIn, user_id: int = Depends(current_user)):
    return await call(user_id, "place_order", lambda db, u: order_service.place(db, u, body.confirmation_id))


@router.get("/api/orders/{order_id}")
async def track(order_id: str, user_id: int = Depends(current_user)):
    return await call(user_id, "track_order", lambda db, u: order_service.track(db, u, order_id))


@router.post("/api/orders/{order_id}/cancel")
async def cancel(order_id: str, user_id: int = Depends(current_user)):
    return await call(user_id, "cancel_order", lambda db, u: order_service.cancel(db, u, order_id))


@router.get("/healthz")
async def healthz():
    async with Session() as db:
        r = await db.scalar(select(func.count()).select_from(Restaurant))
        d = await db.scalar(select(func.count()).select_from(Dish))
    return JSONResponse({"restaurants": r, "dishes": d}, status_code=200 if r and d else 503)
