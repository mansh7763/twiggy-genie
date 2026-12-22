from urllib.parse import parse_qs, urlsplit, urlunsplit

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config import settings


def engine_args(url: str) -> tuple[str, dict]:
    """Turn a plain Postgres URL (including Neon's) into asyncpg form."""
    if url.startswith("sqlite"):
        return url.replace("sqlite://", "sqlite+aiosqlite://", 1), {}
    parts = urlsplit(url)
    query = parse_qs(parts.query)
    # statement_cache_size=0 is needed behind Neon's pooler.
    args: dict = {"statement_cache_size": 0}
    if query.get("sslmode", ["disable"])[0] != "disable":
        args["ssl"] = "require"
    return urlunsplit(("postgresql+asyncpg", parts.netloc, parts.path, "", "")), args


_url, _args = engine_args(settings.database_url)
engine = create_async_engine(_url, connect_args=_args, pool_pre_ping=True)
Session = async_sessionmaker(engine, expire_on_commit=False)
