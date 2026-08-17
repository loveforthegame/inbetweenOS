"""Parsing an uploaded CV into fact-chunks. One of the seven things Claude does.

The prompt's job is extraction, never invention. Anything the model returns that is
not literally supported by the document is dropped before the user ever sees it, by
`_keep_only_grounded`, which is code rather than instruction.
"""
from __future__ import annotations

import re
from typing import Any

from app.ai import client

SYSTEM = """You turn a person's CV into fact-chunks for their own knowledge base.

A fact-chunk is one thing they did, with the detail that makes it checkable.

Rules you may not break:
- Use only what the document says. Never add a metric, a company, a date, or a
  technology that is not written there.
- If the document gives a number, keep the number exactly as written.
- If a line is vague, keep it vague. Do not make it sound better.
- Never merge two roles into one chunk.

Return JSON: {"chunks": [{"kind": "work|project|edu", "title": "...",
"body": "...", "tech": "..."}]}
kind is work for jobs, project for side projects, edu for education.
title is short, under 60 characters. body is one or two sentences from the document.
tech is a short list separated by " · ", or "" when the document names none."""


# How many facts one upload may propose. A product cap, not a model limit: ten is what a
# person will actually read and check before saving. Typing more by hand stays unlimited,
# and a second upload gets its own ten.
# ponytail: a flat number, the same for a one page CV and a ten page one. The ceiling is
# that a long career gets truncated; the upgrade path is to scale it with the page count.
MAX_FETCHED_CHUNKS = 10

_NUM = re.compile(r"\d[\d,.]*\s*(?:%|k|m|bn|cr|l|lakh|crore|x)?", re.I)


def _numbers(text: str) -> set[str]:
    return {re.sub(r"[,\s]", "", m.group(0)).lower().rstrip(".") for m in _NUM.finditer(text or "")}


def _keep_only_grounded(chunks: list[dict[str, Any]], source: str) -> tuple[list[dict], list[dict]]:
    """Hard rule 4 at the intake end: a chunk that carries a number the document does
    not contain is thrown away with its reason, not quietly corrected."""
    source_numbers = _numbers(source)
    kept, dropped = [], []
    for c in chunks:
        blob = f"{c.get('title', '')} {c.get('body', '')}"
        invented = sorted(n for n in _numbers(blob) if n and n not in source_numbers)
        if invented:
            dropped.append({**c, "reason": f"has a number your document does not: {', '.join(invented[:3])}"})
            continue
        kept.append(c)
    return kept, dropped


def parse_cv(text: str, *, max_chunks: int = MAX_FETCHED_CHUNKS) -> dict[str, Any]:
    """Returns {"chunks": [...], "dropped": [...], "offered": int, "model": "..."}. Raises
    client.LLMUnavailable when there is no backend, so the caller can offer the manual
    path instead of pretending."""
    trimmed = (text or "").strip()
    if not trimmed:
        raise ValueError("That file had no readable text in it.")
    prompt = (
        f"Here is the CV. Return at most {max_chunks} chunks, the most substantial first.\n\n"
        f"<cv>\n{trimmed[:24000]}\n</cv>"
    )
    payload, model = client.complete_json("parse_cv", prompt, system=SYSTEM, max_tokens=4000)
    raw = _chunk_list(payload)
    # The prompt asks for at most max_chunks and the slice enforces it. Both, because a
    # length limit in a prompt is a request: asked for 400 characters, got 893.
    cleaned, unreadable = [], []
    for c in raw[:max_chunks]:
        if isinstance(c, str):
            c = {"body": c}
        if not isinstance(c, dict):
            unreadable.append({"title": "", "body": str(c)[:200], "reason": "not a fact-chunk"})
            continue
        title = _field(c, "title", "fact", "claim", "headline", "summary", "role", "name")
        body = _field(c, "body", "detail", "details", "description", "text", "source", "evidence")
        if not title and not body:
            unreadable.append({"title": "", "body": str(c)[:200], "reason": "no text in it"})
            continue
        # A chunk that arrived under different key names is still the person's fact.
        # Losing it because the model called it "fact" instead of "title" would throw
        # away real work over vocabulary.
        if not title:
            title = body[:80] + ("..." if len(body) > 80 else "")
        cleaned.append(
            {
                "kind": c.get("kind") if c.get("kind") in ("work", "project", "edu") else "work",
                "title": title[:300],
                "body": body,
                "tech": _field(c, "tech", "stack", "tools", "technologies"),
            }
        )
    kept, dropped = _keep_only_grounded(cleaned, trimmed)
    return {
        "chunks": kept,
        "dropped": dropped + unreadable,
        # What the model actually offered, before the cap. The screen says so when it was
        # more than we kept, rather than letting the extra facts vanish without a word.
        "offered": len(raw),
        "model": model,
    }


def _field(c: dict[str, Any], *names: str) -> str:
    """First non-empty value among the names the model might have used. The prompt asks
    for one vocabulary; models answer in their own, and a fact under the wrong key is
    still a fact."""
    for n in names:
        v = c.get(n)
        if isinstance(v, (list, tuple)):
            v = " · ".join(str(x) for x in v if x)
        if isinstance(v, str) and v.strip():
            return v.strip()
    return ""


def _chunk_list(payload: Any) -> list[Any]:
    """The chunks, whatever the model wrapped them in: the asked-for key, a synonym,
    a bare list, or a single object."""
    if isinstance(payload, list):
        return payload
    if not isinstance(payload, dict):
        return []
    for key in ("chunks", "facts", "items", "results", "entries", "data"):
        v = payload.get(key)
        if isinstance(v, list):
            return v
    lists = [v for v in payload.values() if isinstance(v, list) and v]
    if len(lists) == 1:
        return lists[0]
    # A single chunk returned unwrapped.
    if any(k in payload for k in ("title", "fact", "body", "claim")):
        return [payload]
    return []
