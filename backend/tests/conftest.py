"""Shared test setup.

Tests run against the separate `truevalue_test` database (never the demo database) and force an empty
OpenAI key, so no test can reach a provider (except opt-in live tests: LIVE_AI=1 pytest -m live). Graph tests inject a fake model via `set_llm_override`;
fakes live only under tests/.
"""

from __future__ import annotations

import asyncio
import os
import sys

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

_DEV = os.environ.get("DATABASE_URL", "postgresql+psycopg://truevalue:truevalue@127.0.0.1:5434/truevalue")
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", _DEV.rsplit("/", 1)[0] + "/truevalue_test")
# Live tests are an explicit opt-in (LIVE_AI=1 + `pytest -m live`); every other run cannot reach a provider.
LIVE_AI = os.environ.get("LIVE_AI") == "1"
if not LIVE_AI:
    os.environ["OPENAI_API_KEY"] = ""
os.environ["ENABLE_CLOUD_TTS"] = "false"
os.environ.setdefault("SESSION_SECRET", "test-only-session-secret-not-for-use-anywhere-0123456789")
os.environ["REFERENCE_DATE"] = "2026-12-27"

import httpx
import pytest

from app.config import get_settings

get_settings.cache_clear()
assert get_settings().database_url.endswith("/truevalue_test"), "tests must never run against the demo database"


def _migrate() -> None:
    from alembic import command
    from alembic.config import Config

    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    cfg = Config(os.path.join(here, "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(here, "migrations"))
    cfg.attributes["database_url"] = get_settings().database_url
    command.upgrade(cfg, "head")


@pytest.fixture(scope="session")
async def seeded():
    """Fresh schema + demo seed once per session (the seed is idempotent)."""
    _migrate()
    from app.seed import seed

    out = await seed(reset=True)
    yield out
    from app.db import reset_engine

    await reset_engine()


@pytest.fixture(autouse=True)
def _reset_limits():
    from app.modules.identity.security import limiter

    limiter.reset()
    yield


@pytest.fixture
async def app_(seeded):
    from app.main import app

    return app


class Api:
    """Thin client that carries cookies and echoes the CSRF cookie in the header, like the SPA does."""

    def __init__(self, client: httpx.AsyncClient):
        self.c = client

    def _h(self, url: str) -> dict:
        tok = self.c.cookies.get("tv_pcsrf" if "/api/v1/public/" in url else "tv_csrf")
        return {"x-csrf-token": tok} if tok else {}

    async def get(self, url, **kw):
        return await self.c.get(url, headers=self._h(url), **kw)

    async def post(self, url, **kw):
        return await self.c.post(url, headers=self._h(url), **kw)

    async def patch(self, url, **kw):
        return await self.c.patch(url, headers=self._h(url), **kw)

    async def login(self, email: str, password: str = "TrueValue-demo-2026"):
        r = await self.c.post("/api/v1/auth/login", json={"email": email, "password": password})
        assert r.status_code == 200, r.text
        return r.json()


@pytest.fixture
def fake():
    """Test-only scripted model (tests/fakes.py) injected into the graph."""
    from app.modules.ai.llm import set_llm_override
    from tests.fakes import ScriptedLLM

    llm = ScriptedLLM()
    set_llm_override(llm)
    yield llm
    set_llm_override(None)


@pytest.fixture
async def client(app_):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app_), base_url="http://testserver") as c:
        yield Api(c)


@pytest.fixture
async def make_client(app_):
    clients = []

    async def _make() -> Api:
        c = httpx.AsyncClient(transport=httpx.ASGITransport(app=app_), base_url="http://testserver")
        clients.append(c)
        return Api(c)

    yield _make
    for c in clients:
        await c.aclose()


async def vehicle_id(api: Api, stock_id: str) -> int:
    r = await api.get("/api/v1/vehicles")
    assert r.status_code == 200, r.text
    for v in r.json()["vehicles"]:
        if v["stock_id"] == stock_id:
            return v["vehicle_id"]
    raise AssertionError(f"{stock_id} not visible")
