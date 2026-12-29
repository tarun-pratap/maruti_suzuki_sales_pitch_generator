"""FastAPI application: one modular monolith, one database, React served same-origin."""

from __future__ import annotations

import asyncio
import logging
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

if sys.platform == "win32":  # psycopg async needs the selector loop on Windows
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from app.api import v1_ops, v1_public, v1_staff, v1_visits
from app.config import get_settings

log = logging.getLogger("truevalue")


@asynccontextmanager
async def lifespan(app: FastAPI):
    from app.modules.ai.service import mark_interrupted_runs
    try:
        await mark_interrupted_runs()
    except Exception:  # noqa: BLE001
        log.warning("could not mark interrupted runs (database not ready?)")
    yield


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(title="True Value AI Sales Copilot (fictional demo)", version="0.1.0", lifespan=lifespan,
                  docs_url="/api/docs", openapi_url="/api/openapi.json")
    app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in s.allowed_origins.split(",") if o.strip()],
                       allow_credentials=True, allow_methods=["GET", "POST", "PATCH", "DELETE"],
                       allow_headers=["content-type", "x-csrf-token"])

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        resp = await call_next(request)
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("Referrer-Policy", "no-referrer")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        if request.url.path.startswith("/api/"):
            resp.headers.setdefault("Cache-Control", "no-store")
        return resp

    @app.exception_handler(RequestValidationError)
    async def validation_handler(request: Request, exc: RequestValidationError):
        errs = [{"field": ".".join(str(x) for x in e["loc"][1:]), "cause": e["msg"]} for e in exc.errors()]
        return JSONResponse(status_code=422, content={"detail": {"code": "invalid_input",
                                                                 "message": "Some fields are invalid.", "errors": errs}})

    for r in (v1_staff.router, v1_visits.router, v1_public.router, v1_ops.router):
        app.include_router(r)

    dist = Path(s.frontend_dist)
    if dist.is_dir() and (dist / "index.html").is_file():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        async def spa(path: str):
            if path.startswith("api/"):
                return JSONResponse(status_code=404, content={"detail": {"code": "not_found", "message": "Not found"}})
            f = (dist / path).resolve()
            if path and f.is_file() and str(f).startswith(str(dist.resolve())):
                return FileResponse(f)
            return FileResponse(dist / "index.html", headers={"Cache-Control": "no-store"})
    return app


app = create_app()
