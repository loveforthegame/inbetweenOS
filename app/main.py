"""FastAPI app. Local, single process, serves the frontend and the API from one port.

api/ is thin on purpose: validation and shape only. Every action has exactly one
implementation in services/, which is what makes v1.1's Alfred an addition rather than
a rewrite.
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api import jobs, onboarding, profile, settings, today, tracker
from app.config import get_settings

log = logging.getLogger(__name__)

WEB = Path(__file__).resolve().parents[1] / "web"


def run_migrations() -> None:
    """Bring the database up to date on boot. A local-first app has no separate deploy
    step, so this is the deploy step."""
    from alembic import command
    from alembic.config import Config

    root = Path(__file__).resolve().parents[1]
    cfg = Config(str(root / "alembic.ini"))
    cfg.set_main_option("script_location", str(root / "app" / "alembic"))
    command.upgrade(cfg, "head")


@asynccontextmanager
async def lifespan(app: FastAPI):
    s = get_settings()
    s.ensure_dirs()
    run_migrations()
    _arm_schedule(s.user_id)
    yield
    from app.services import scheduler

    scheduler.shutdown()


def _arm_schedule(user_id: str) -> None:
    """If the daily toggle was on when the app was last closed, it is on now."""
    from app.db.session import session_scope
    from app.services import scheduler, settings_svc

    try:
        with session_scope() as db:
            row = settings_svc.get_schedule(db, user_id)
            if row.daily_enabled:
                scheduler.sync(user_id, row)
    except Exception:
        log.exception("could not arm the daily hunt")


app = FastAPI(title="Job Seeker OS", version="1.0.0", lifespan=lifespan)

@app.middleware("http")
async def one_transaction_per_request(request: Request, call_next):
    """Open a session lazily, and COMMIT before the response leaves this process.

    A FastAPI `yield` dependency would tear down at an unspecified moment relative to
    the response. For a request that writes 3,500 rows in one go, that gap was long
    enough for the browser's next read to land on the previous snapshot and render an
    empty Today. Committing here removes the question.
    """
    request.state.db = None
    try:
        response = await call_next(request)
    except Exception:
        db = getattr(request.state, "db", None)
        if db is not None:
            db.rollback()
            db.close()
            request.state.db = None
        raise
    db = getattr(request.state, "db", None)
    if db is not None:
        try:
            if response.status_code >= 400:
                db.rollback()
            else:
                db.commit()
        finally:
            db.close()
            request.state.db = None
    return response


app.include_router(today.router)
app.include_router(jobs.router)
app.include_router(tracker.router)
app.include_router(profile.router)
app.include_router(settings.router)
app.include_router(onboarding.router)


@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    """An honest message beats a stack trace the user cannot act on."""
    log.exception("unhandled error on %s", request.url.path)
    return JSONResponse(
        status_code=500,
        content={
            "detail": (
                "Something on your machine went wrong and the step was stopped. "
                f"Nothing was sent. ({exc.__class__.__name__})"
            )
        },
    )


@app.get("/api/health")
def health():
    from app.ai import client
    from app.services import embeddings

    return {
        "ok": True,
        "home": str(get_settings().home),
        "brain": client.detect_backend(),
        "embeddings": embeddings.available(),
    }


app.mount("/static", StaticFiles(directory=str(WEB)), name="static")


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


@app.get("/{path:path}")
def spa(path: str):
    """Routing lives in the URL hash, so any other path is a mistyped one. Send it to
    the app rather than a 404 page nobody wants."""
    if path.startswith("api/"):
        return JSONResponse(status_code=404, content={"detail": "No such endpoint."})
    return FileResponse(WEB / "index.html")
