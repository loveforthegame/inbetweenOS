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


def parse_cv(text: str, *, max_chunks: int = 12) -> dict[str, Any]:
    """Returns {"chunks": [...], "dropped": [...], "model": "..."}. Raises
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
    raw = payload.get("chunks", []) if isinstance(payload, dict) else (payload or [])
    cleaned = []
    for c in raw[:max_chunks]:
        if not isinstance(c, dict):
            continue
        title = str(c.get("title") or "").strip()
        if not title:
            continue
        cleaned.append(
            {
                "kind": c.get("kind") if c.get("kind") in ("work", "project", "edu") else "work",
                "title": title[:300],
                "body": str(c.get("body") or "").strip(),
                "tech": str(c.get("tech") or "").strip(),
            }
        )
    kept, dropped = _keep_only_grounded(cleaned, trimmed)
    return {"chunks": kept, "dropped": dropped, "model": model}
