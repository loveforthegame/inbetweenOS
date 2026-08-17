"""Local embeddings. bge-small-en-v1.5 via sentence-transformers, on this machine,
no API key, nothing leaves the laptop.

The model is an optional install (~130MB plus torch). When it is absent, semantic
search says so. It does NOT quietly fall back to keyword matching and call that
"search by meaning": a number or a ranking the user cannot trust is worse than an
honest gap, which is the same rule as hard rule 4 applied to search.
"""
from __future__ import annotations

import array
import math
import os
import threading
from typing import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import Job, JobEmbedding, KbChunk

_model = None
_load_error: str | None = None

# One load at a time. FastAPI runs sync endpoints on a threadpool, so two requests can
# reach an unloaded model together; two torch loads racing on Windows took the whole
# server down with an abort and no traceback, mid-hunt.
_load_lock = threading.Lock()

# Torch ships its own OpenMP runtime and Windows already has one. When both initialise
# in the same process the second one calls abort(), which is a dead server rather than
# an exception. Both of these are set before torch is imported, and only if the user
# has not chosen their own values.
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
os.environ.setdefault("OMP_NUM_THREADS", "1")


class EmbeddingsUnavailable(RuntimeError):
    pass


def _load():
    if _model is not None:
        return _model
    with _load_lock:
        return _load_once()


def _load_once():
    global _model, _load_error
    if _model is not None:
        return _model
    if _load_error is not None:
        raise EmbeddingsUnavailable(_load_error)
    try:
        from sentence_transformers import SentenceTransformer  # type: ignore
    except Exception:
        _load_error = (
            "Search by meaning needs the local embedding model, which is not installed yet. "
            "Install it once with: pip install 'inbetween[embeddings]'"
        )
        raise EmbeddingsUnavailable(_load_error)
    try:
        _model = SentenceTransformer(get_settings().embedding_model)
    except Exception as exc:  # first run with no internet, or a broken cache
        _load_error = (
            "The embedding model could not be loaded. The first run needs internet once "
            f"to download it. ({exc})"
        )
        raise EmbeddingsUnavailable(_load_error)
    return _model


def available() -> bool:
    try:
        _load()
        return True
    except EmbeddingsUnavailable:
        return False


def unavailable_reason() -> str | None:
    try:
        _load()
        return None
    except EmbeddingsUnavailable as exc:
        return str(exc)


def encode(texts: list[str]) -> list[list[float]]:
    model = _load()
    vecs = model.encode(texts, normalize_embeddings=True)
    return [list(map(float, v)) for v in vecs]


def pack(vec: Iterable[float]) -> bytes:
    return array.array("f", vec).tobytes()


def unpack(blob: bytes) -> list[float]:
    a = array.array("f")
    a.frombytes(blob)
    return list(a)


def cosine(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


def chunk_text(c: KbChunk) -> str:
    return " ".join(p for p in (c.title, c.body, c.tech) if p)


def embed_chunk(db: Session, chunk: KbChunk) -> bool:
    """Best effort. A missing model must never block saving a fact the user verified."""
    try:
        vec = encode([chunk_text(chunk)])[0]
    except EmbeddingsUnavailable:
        return False
    chunk.embedding = pack(vec)
    chunk.embedding_model = get_settings().embedding_model
    db.flush()
    return True


def backfill_chunks(db: Session, user_id: str) -> int:
    """Called after the model becomes available, so chunks saved before it arrived
    become searchable rather than silently invisible."""
    rows = list(
        db.scalars(
            select(KbChunk).where(KbChunk.user_id == user_id, KbChunk.embedding.is_(None))
        )
    )
    done = 0
    for c in rows:
        if embed_chunk(db, c):
            done += 1
    return done


def search_chunks(db: Session, user_id: str, query: str, top_k: int = 50) -> list[tuple[KbChunk, float]]:
    """Raises EmbeddingsUnavailable rather than inventing a ranking."""
    qvec = encode([query])[0]
    backfill_chunks(db, user_id)
    rows = list(db.scalars(select(KbChunk).where(KbChunk.user_id == user_id)))
    scored = []
    for c in rows:
        if not c.embedding:
            continue
        scored.append((c, cosine(qvec, unpack(c.embedding))))
    scored.sort(key=lambda t: t[1], reverse=True)
    return scored[:top_k]


def job_text(job: Job) -> str:
    return " ".join(p for p in (job.title, job.company_name, job.description[:4000]) if p)


def embed_job(db: Session, job: Job) -> bool:
    try:
        vec = encode([job_text(job)])[0]
    except EmbeddingsUnavailable:
        return False
    existing = db.get(JobEmbedding, job.id)
    blob = pack(vec)
    if existing:
        existing.vector = blob
        existing.dim = len(vec)
        existing.model = get_settings().embedding_model
    else:
        db.add(
            JobEmbedding(job_id=job.id, vector=blob, dim=len(vec), model=get_settings().embedding_model)
        )
    db.flush()
    return True


def chunk_vectors(db: Session, user_id: str) -> list[tuple[str, list[float]]]:
    """Every chunk the user has, with its title, so a score can say WHICH of their own
    facts a job is close to rather than only how close."""
    rows = list(db.scalars(select(KbChunk).where(KbChunk.user_id == user_id)))
    return [(c.title, unpack(c.embedding)) for c in rows if c.embedding]


TOP_K = 3


def top_similarity(
    vectors: list[tuple[str, list[float]]], job_vec: list[float], k: int = TOP_K
) -> tuple[float | None, list[str]]:
    """How close this job sits to the facts you actually have, measured against your best
    few rather than your average.

    The average of every chunk was the old measure, and it punished having a full
    knowledge base: three chunks matching a job perfectly were diluted by twelve about
    something else, so a strong match and a weak one landed within a few points of each
    other. Three is the count because a person's fit for a role usually lives in one job
    plus a project or two, and one alone rewards a lucky chunk.
    """
    if not vectors or not job_vec:
        return (None, [])
    scored = sorted(
        ((cosine(job_vec, v), title) for title, v in vectors), key=lambda t: -t[0]
    )[:k]
    if not scored:
        return (None, [])
    return (sum(s for s, _ in scored) / len(scored), [title for _, title in scored])


def reset_for_tests() -> None:
    global _model, _load_error
    _model = None
    _load_error = None
    from app.scoring import skills

    skills.clear_cache()
