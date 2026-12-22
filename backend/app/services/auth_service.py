import hashlib
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import AppError
from app.models import Token, User
from app.rules.diet import normalize_diet
from app.rules.eta import normalize_city

_hasher = PasswordHasher()


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


async def issue_token(db: AsyncSession, user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    db.add(Token(token_hash=_hash_token(token), user_id=user_id))
    return token


async def user_for_token(db: AsyncSession, token: str) -> User | None:
    return await db.scalar(
        select(User).join(Token, Token.user_id == User.id).where(Token.token_hash == _hash_token(token))
    )


def clean_profile(data: dict) -> dict:
    """Validate the profile fields that were provided."""
    out = dict(data)
    try:
        if out.get("diet") is not None:
            out["diet"] = normalize_diet(out["diet"])
        if out.get("city") is not None:
            out["city"] = normalize_city(out["city"])
    except ValueError as exc:
        raise AppError("INVALID_ARGUMENT", str(exc)) from exc
    if out.get("allergens") is not None:
        out["allergens"] = [a.strip().lower() for a in out["allergens"] if a.strip()]
    return {k: v for k, v in out.items() if v is not None}


async def create_user(db: AsyncSession, profile: dict, **extra) -> User:
    user = User(**clean_profile(profile), **extra)
    db.add(user)
    await db.flush()
    return user


async def signup(db: AsyncSession, email: str, password: str, profile: dict) -> str:
    try:
        user = await create_user(db, profile, email=email.strip().lower(), password_hash=_hasher.hash(password))
    except IntegrityError as exc:
        raise AppError("EMAIL_TAKEN", "An account with this email already exists.") from exc
    return await issue_token(db, user.id)


async def login(db: AsyncSession, email: str, password: str) -> str:
    user = await db.scalar(select(User).where(User.email == email.strip().lower()))
    if user and user.password_hash:
        try:
            _hasher.verify(user.password_hash, password)
            return await issue_token(db, user.id)
        except VerifyMismatchError:
            pass
    raise AppError("BAD_CREDENTIALS", "Email or password is wrong.")


def profile_of(user: User) -> dict:
    return {k: getattr(user, k) for k in ("email", "diet", "allergens", "city", "address", "lat", "lng", "budget")}
