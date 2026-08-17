"""The drafted opener, and the coaching card.

Both carry the user's name, so both run on the artifact model (hard rule 8, enforced in
`ai/client.model_for`).

Neither can send anything. There is no send tool in this codebase.
"""
from __future__ import annotations

from typing import Any

from app.ai import client  # noqa: F401  (re-exported for callers that catch LLMUnavailable)

# A cold message people actually read. The prompt asks for it; this enforces it.
OPENER_MAX_CHARS = 480

OPENER_SYSTEM = """You draft a short first message to one person about one role.

You are given the candidate's verified fact-chunks, the role, and who they are writing
to. Use only those facts.

Rules:
- Under 400 characters. Three sentences at most.
- One concrete thing they did, drawn from a chunk, that bears on this role.
- One specific observation about the company's problem, only if the job description
  supports it. Otherwise leave it out.
- End with a small, easy ask.
- No flattery. No "I am passionate about". No invented numbers.

Return JSON: {"text": "...", "used_chunks": [ids]}"""

COACH_SYSTEM = """You write one coaching card for a candidate about one startup role.

Two short paragraphs, no more:
1. The hardest question they will be asked, given the gap between their chunks and this
   job description, and the specific story from their chunks that answers it.
2. One optional piece of work that would prove they think in this company's domain.
   Say plainly that it is optional.

Use only their verified chunks. Never claim they have experience they do not.

Return JSON: {"question": "...", "answer": "...", "optional_work": "..."}"""


def _chunk_block(chunks: list[dict[str, Any]]) -> str:
    return "\n".join(
        f"- [KB #{c.get('id')}] {c.get('title')}: {c.get('body')}" for c in chunks
    )


def draft(
    *,
    job_title: str,
    company: str,
    description: str,
    chunks: list[dict[str, Any]],
    to_who: str,
    candidate_name: str = "",
) -> dict[str, Any]:
    if not chunks:
        raise ValueError("An opener is written from your chunks, and there are none yet.")
    prompt = (
        f"WRITING TO: {to_who}\n"
        f"ROLE: {job_title} at {company}\n"
        f"FROM: {candidate_name or 'the candidate'}\n\n"
        f"JOB DESCRIPTION:\n{(description or '')[:5000]}\n\n"
        f"THEIR VERIFIED CHUNKS:\n{_chunk_block(chunks)}"
    )
    payload, model = client.complete_json("opener", prompt, system=OPENER_SYSTEM, max_tokens=800)
    text = _first_text(payload)
    if not text:
        # Better a stated failure than an empty message the user might copy and send.
        raise client.LLMUnavailable(
            "The opener came back empty. Try again, or copy the address and write it yourself."
        )
    # The prompt says 400 characters and the model returned 893. Nobody reads a cold
    # message that long, so the limit is applied here rather than requested there.
    text = client.shorten(text, OPENER_MAX_CHARS)
    return {"text": text, "model": model, "chars": len(text)}


# The prompt asks for {"text": ...}; models answer with {"body": ...}, {"message": ...}
# or a bare string just as often. Returning "" from those shapes produced an empty
# opener with a Copy button, which is worse than an error.
_TEXT_KEYS = ("text", "body", "message", "opener", "content", "draft")


def _first_text(payload: Any) -> str:
    if isinstance(payload, str):
        return payload.strip()
    if isinstance(payload, dict):
        for key in _TEXT_KEYS:
            value = payload.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
    if isinstance(payload, list) and payload:
        return _first_text(payload[0])
    return ""


def coach(
    *, job_title: str, company: str, description: str, chunks: list[dict[str, Any]]
) -> dict[str, Any]:
    prompt = (
        f"ROLE: {job_title} at {company}\n\n"
        f"JOB DESCRIPTION:\n{(description or '')[:7000]}\n\n"
        f"THEIR VERIFIED CHUNKS:\n{_chunk_block(chunks)}"
    )
    payload, model = client.complete_json("coach", prompt, system=COACH_SYSTEM, max_tokens=1200)
    if not isinstance(payload, dict):
        raise client.LLMUnavailable("The model did not return a usable coaching card.")
    card = {
        "question": client.shorten(str(payload.get("question") or ""), 220),
        "answer": client.shorten(str(payload.get("answer") or ""), 600),
        "optional_work": client.shorten(
            str(payload.get("optional_work") or payload.get("optional") or ""), 300
        ),
        "model": model,
    }
    if not card["question"] and not card["answer"]:
        raise client.LLMUnavailable("The coaching card came back empty. Try it again.")
    return card
