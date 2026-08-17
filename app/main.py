"""FastAPI app. Local, single process, serves the frontend and the API from one port.

api/ is thin on purpose: validation and shape only. Every action has exactly one
implementation in services/, which is what makes v1.1's Alfred an addition rather than
a rewrite.
"""
from __future__ import annotations

import logging
import threading
from contextlib import asynccontextmanager
from pathlib import Path

# A sync endpoint runs on a worker thread, and those get a small stack on Windows. The
# hunt imports the aggregator stack on first use, and that import chain was deep enough
# to overflow it: the process died with an access violation inside `typing`, no
# traceback, mid-hunt. Set before any worker thread exists, so it applies to all of them.
threading.stack_size(32 * 1024 * 1024)

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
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
    _warm_imports()
    _rescore_stale(s.user_id)
    _arm_schedule(s.user_id)
    yield
    from app.services import scheduler

    scheduler.shutdown()


def _warm_imports() -> None:
    """Heavy optional imports happen here, on the main thread, before any request.

    The hunt runs on a worker thread, and importing the aggregator package there ended
    the process with an access violation and no traceback. Doing it once at startup
    also means the first hunt is not the slowest one.
    """
    from app.connectors import jobspy_src

    try:
        jobspy_src.preload()
    except Exception:
        log.exception("aggregator preload failed, the hunt will report it as a source error")


def _rescore_stale(user_id: str) -> None:
    """Scores written by an older formula are recomputed once, here.

    They cannot be left alone: the factors on those rows measure things the current
    formula does not, so a queue would rank v1 scores against v2 ones. And they cannot be
    recomputed on a page, because the whole point of storing them is that the ring on
    Today and the table on the job kit read the same row.
    """
    from sqlalchemy import select

    from app.db.models import Match
    from app.db.session import session_scope
    from app.scoring import formula
    from app.services import scoring_svc

    try:
        with session_scope() as db:
            rows = list(db.scalars(select(Match).where(Match.user_id == user_id)))
            if not rows:
                return
            if all((m.factors or {}).get("version") == formula.VERSION for m in rows):
                return
            n = scoring_svc.score_all(db, user_id)
            log.info("rescored %s jobs against the v%s formula", n, formula.VERSION)
    except Exception:
        log.exception("could not rescore old matches, the queue may mix two formulas")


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


app = FastAPI(title="inbetween_", version="1.1.0", lifespan=lifespan)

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


class FreshFiles(StaticFiles):
    """Serve the frontend without letting the browser keep it.

    Chrome caches ES modules hard. After an update that meant the app on screen could be
    the old one while the files on disk were new, which is a confusing bug to be handed
    by your own laptop. Everything here is served from localhost, so there is nothing to
    save by caching it.
    """

    def is_not_modified(self, *args, **kwargs) -> bool:  # noqa: D102
        return False

    async def get_response(self, path: str, scope):
        response = await super().get_response(path, scope)
        response.headers["Cache-Control"] = "no-store, must-revalidate"
        return response


app.mount("/static", FreshFiles(directory=str(WEB)), name="static")


def _asset_stamp() -> str:
    """Newest mtime under web/, as a short string.

    A no-store header does not help once Chrome has the module graph in its disk cache:
    it never asks again. Stamping the entry module's URL gives every edit a new URL, so
    an updated app cannot be served as the old one.
    """
    newest = 0.0
    for p in WEB.rglob("*"):
        if p.suffix in {".js", ".css"}:
            newest = max(newest, p.stat().st_mtime)
    return str(int(newest))


def _index_html() -> str:
    html = (WEB / "index.html").read_text(encoding="utf-8")
    return html.replace('src="/static/js/app.js"', f'src="/static/js/app.js?v={_asset_stamp()}"')


@app.get("/")
def index():
    return HTMLResponse(_index_html(), headers={"Cache-Control": "no-store"})


@app.get("/{path:path}")
def spa(path: str):
    """Routing lives in the URL hash, so any other path is a mistyped one. Send it to
    the app rather than a 404 page nobody wants."""
    if path.startswith("api/"):
        return JSONResponse(status_code=404, content={"detail": "No such endpoint."})
    return HTMLResponse(_index_html(), headers={"Cache-Control": "no-store"})
