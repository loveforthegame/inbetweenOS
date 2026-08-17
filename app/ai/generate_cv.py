"""Writing CV bullets from chunks. Claude drafts, `services/verify.py` decides.

The model is told the rule, and then the rule is enforced anyway. That belt-and-braces
is deliberate: a prompt is a request, and hard rule 4 is not negotiable.
"""
from __future__ import annotations

from typing import Any

from app.ai import client

SYSTEM = """You write resume bullets for one specific role, using only facts the
candidate has already verified.

You are given their fact-chunks and the job description. Write bullets that reframe
their real work toward this role.

Rules you may not break:
- Every bullet must come from a chunk. Reorder, reframe, emphasise. Never invent.
- Never introduce a number, a percentage, a company, a date, or a technology that is
  not in the chunks. If a chunk says 4, the bullet says 4.
- If the role wants something they do not have, leave it out. Do not imply it.
- One sentence each, under 180 characters, starting with a verb in the past tense.
- No adjectives doing the work of evidence. "Shipped X used by Y" beats "spearheaded".
- The METHOD is a fact too. If the chunk does not say how they did it, do not say how.
  A chunk reading "by pre-generating posts at signup" may not become "using customer
  behaviour data": the number is checked by code, the method is not, so inventing one
  is the easiest way to put a lie in this person's CV.
- No trailing interpretation. End the bullet at the last thing the chunk supports.

Return JSON: {"bullets": ["...", "..."], "left_out": ["what the role wants that their
chunks do not cover"]}"""


# One employer at a time. A single call for a whole CV had no idea which company each
# fact belonged to, so it wrote one flat pile of bullets and the page lost the person's
# jobs, dates and education. Each call here is a fresh, small brief about one job.
#
# The length limits are repeated in code. A prompt asking for 200 characters came back
# with 893 once already, which is why `client.shorten` runs over every line.
ENTRY_SYSTEM = """You rewrite the bullet points under ONE job on a CV, for one specific
role the person is applying to.

You are given: the job they are applying to, that job's ad, the entry from their own CV
(company, title, dates, and the lines they already wrote about it), and their verified
facts.

Rules you may not break:
- Only write about work done at THIS company, in THIS job. If a fact belongs to another
  employer, leave it out. Putting it here would be a lie on their CV.
- Every line must be supported by their own lines for this job or by a verified fact.
  Never invent a number, a percentage, a client, a date, or a tool.
- Keep their facts and change the emphasis. Lead with the part this role cares about.
- Start with a verb in the past tense. "Built", "Ran", "Cut".
- One finished sentence per line, under 150 characters, which is about 22 words. If the
  thought does not fit, say less. Never stop a line mid-phrase to make it fit.
- No adjectives doing the work of evidence. "Shipped X used by Y" beats "spearheaded".
- The method is a fact too. If their line does not say how, do not say how.
- If this job has nothing to offer this role, return an empty list. A short honest CV
  beats a padded one.

Return JSON: {"bullets": ["...", "..."]}"""


def write_entry_bullets(
    *,
    job_title: str,
    company: str,
    description: str,
    entry: dict[str, Any],
    chunks: list[dict[str, Any]],
    count: int = 3,
) -> dict[str, Any]:
    """Bullets for one job on their CV. Returns {"bullets": [...], "model": str}."""
    theirs = "\n".join(f"- {l}" for l in (entry.get("lines") or [])) or "(no lines in their file)"
    prompt = (
        f"THEY ARE APPLYING TO: {job_title} at {company}\n\n"
        f"THAT JOB'S AD:\n{(description or '')[:6000]}\n\n"
        f"THE ENTRY ON THEIR CV:\n"
        f"Company: {entry.get('org') or 'not stated'}\n"
        f"Title: {entry.get('role') or 'not stated'}\n"
        f"Dates: {entry.get('dates') or 'not stated'}\n"
        f"What they wrote about it:\n{theirs}\n\n"
        f"THEIR VERIFIED FACTS:\n{_chunk_block(chunks)}\n\n"
        f"Write up to {count} lines for this job, strongest first."
    )
    payload, model = client.complete_json("cv_entry", prompt, system=ENTRY_SYSTEM, max_tokens=1200)
    bullets = payload.get("bullets", []) if isinstance(payload, dict) else (payload or [])
    return {"bullets": _texts(bullets)[:count], "model": model}


def _chunk_block(chunks: list[dict[str, Any]]) -> str:
    lines = []
    for c in chunks:
        lines.append(
            f"- [KB #{c.get('id')}] {c.get('title')}: {c.get('body')}"
            + (f" (tech: {c.get('tech')})" if c.get("tech") else "")
        )
    return "\n".join(lines)


def write_bullets(
    *, job_title: str, company: str, description: str, chunks: list[dict[str, Any]], count: int = 6
) -> dict[str, Any]:
    if not chunks:
        raise ValueError(
            "There is nothing in your knowledge base yet, so there is nothing a CV may claim. "
            "Add a chunk or upload your CV first."
        )
    prompt = (
        f"ROLE: {job_title} at {company}\n\n"
        f"JOB DESCRIPTION:\n{(description or '')[:9000]}\n\n"
        f"THEIR VERIFIED CHUNKS:\n{_chunk_block(chunks)}\n\n"
        f"Write up to {count} bullets, strongest first."
    )
    payload, model = client.complete_json("generate_cv", prompt, system=SYSTEM, max_tokens=2500)
    bullets = payload.get("bullets", []) if isinstance(payload, dict) else (payload or [])
    left_out = payload.get("left_out", []) if isinstance(payload, dict) else []
    texts = _texts(bullets)[:count]
    if not texts:
        # Silently returning zero bullets rendered as "no CV built yet" with no reason,
        # which reads as the button doing nothing.
        raise client.LLMUnavailable(
            "The model returned no bullets. Try building it again."
        )
    return {
        "bullets": texts,
        "left_out": [str(x).strip() for x in left_out][:5],
        "model": model,
    }


def _texts(items: list) -> list[str]:
    """Take the line whatever shape it came back in.

    The prompt asks for a list of strings; models routinely answer with a list of
    objects carrying the line plus its evidence. Stringifying those produced a Python
    dict repr as a resume bullet, which then failed the trace check for the wrong
    reason. The seam accepts both rather than arguing with the model about JSON.
    """
    out: list[str] = []
    for b in items or []:
        if b is None:
            continue
        if isinstance(b, dict):
            text = b.get("text") or b.get("bullet") or b.get("line") or ""
        else:
            text = b
        text = str(text).strip()
        if text:
            out.append(text)
    return out


STEER_SYSTEM = """You rewrite ONE resume bullet to the candidate's instruction.

Same rules: only facts already in the chunks, never a new number, never a new company
or technology. If the instruction asks for something the chunks do not support, say so
instead of writing it.

Return JSON: {"bullet": "...", "refused": null} or {"bullet": null, "refused": "why"}"""


def steer(*, bullet: str, instruction: str, chunks: list[dict[str, Any]]) -> dict[str, Any]:
    prompt = (
        f"CURRENT BULLET:\n{bullet}\n\n"
        f"INSTRUCTION:\n{instruction}\n\n"
        f"THEIR VERIFIED CHUNKS:\n{_chunk_block(chunks)}"
    )
    payload, model = client.complete_json("steer_bullet", prompt, system=STEER_SYSTEM, max_tokens=700)
    if isinstance(payload, str):
        return {"bullet": payload.strip() or None, "refused": None, "model": model}
    if not isinstance(payload, dict):
        raise client.LLMUnavailable("The model did not return a usable rewrite.")
    # Same tolerance as write_bullets: the key the model picked should not decide
    # whether the user's steer appears to have done nothing.
    line = ""
    for key in ("bullet", "text", "line", "rewrite", "revised", "result"):
        value = payload.get(key)
        if isinstance(value, str) and value.strip():
            line = value.strip()
            break
    refused = ""
    for key in ("refused", "reason", "refusal", "error"):
        value = payload.get(key)
        if isinstance(value, str) and value.strip():
            refused = value.strip()
            break
    if not line and not refused:
        raise client.LLMUnavailable("The rewrite came back empty. Try saying it another way.")
    return {"bullet": line or None, "refused": refused or None, "model": model}


READBACK_SYSTEM = """You are the last check before a generated CV reaches its owner.

You are given the exact text extracted back OUT of the finished PDF file, plus the role
it was written for.

Every factual claim in this document has ALREADY been verified against the candidate's
own knowledge base by code that runs before you. Do not re-check the facts, do not ask
for sources, and do not flag claims as unverified. That is not your job here.

Your job is exactly two questions about the FILE:

1. Did the text survive the render? Look for truncated lines, characters replaced with
   question marks, bullets out of order, or two lines run together.
2. Is anything on the page irrelevant to this role, or obviously in the wrong place?

If neither is a problem, say so and set ok to true. A cautious "maybe" is not a finding:
only report something you can point at in the text.

Return JSON: {"ok": true|false, "note": "one sentence the person can act on, or an empty
string when there is nothing to act on", "problems": ["the specific line or symptom"]}"""


def readback(*, pdf_text: str, job_title: str, company: str) -> dict[str, Any]:
    prompt = (
        f"ROLE: {job_title} at {company}\n\n"
        f"TEXT READ BACK FROM THE GENERATED PDF:\n{(pdf_text or '')[:12000]}"
    )
    payload, model = client.complete_json("readback", prompt, system=READBACK_SYSTEM, max_tokens=900)
    if not isinstance(payload, dict):
        return {"ok": None, "note": "The read-back check could not be completed.", "model": model}
    return {
        "ok": bool(payload.get("ok")),
        "note": str(payload.get("note") or "").strip(),
        "problems": [str(p) for p in (payload.get("problems") or [])][:5],
        "model": model,
    }
