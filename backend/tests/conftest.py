import asyncio
import os
import tempfile

# Set TEST_DATABASE_URL to run the same tests against Postgres.
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL") or (
    "sqlite:///" + os.path.join(tempfile.mkdtemp(), "test.db").replace("\\", "/")
)

import pytest  # noqa: E402

from app.db import Session, engine  # noqa: E402
from app.runner import execute  # noqa: E402
from app.seed import seed  # noqa: E402
from app.services import auth_service  # noqa: E402


@pytest.fixture(scope="session")
def run():
    with asyncio.Runner() as runner:
        runner.run(seed())
        yield runner.run
        runner.run(engine.dispose())


@pytest.fixture
def make_user(run):
    def make(diet="nonveg", allergens=(), city="Bengaluru", budget=500):
        async def create():
            async with Session() as db, db.begin():
                user = await auth_service.create_user(
                    db, {"diet": diet, "allergens": list(allergens), "city": city, "budget": budget}, is_eval=True)
                return user.id

        return run(create())

    return make


@pytest.fixture
def call(run):
    """call(user_id, service_function, *args) -> {ok, data, error}"""
    def _call(user_id, fn, *args):
        return run(execute(user_id, "test", lambda db, user: fn(db, user, *args)))

    return _call
