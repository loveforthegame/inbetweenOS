"""The ATS layout assessment and its named problem.

The FACTS are measured, not asked: column count, section order, font kind and date
format all come from `services/resume_intake.learn_template`, which reads the file.
Claude's job is to name the consequence in a sentence the user can act on.

When no backend is available the measured sentence stands on its own. The check never
disappears just because the model is not there.
"""
from __future__ import annotations

from typing import Any

from app.ai import client

SYSTEM = """You assess one resume layout for applicant tracking systems.

You are given MEASURED facts about the file. Do not speculate beyond them.

Say, in one or two sentences a person can act on:
- the single biggest parsing risk, named specifically
- what parses fine, so they know it is not all bad

Never invent a problem the measurements do not support. If the layout is clean, say so.

Return JSON: {"problem": "..." or null, "safe": "what parses fine",
"recommend": "mirror" | "safe"}"""


def assess(template: dict[str, Any]) -> dict[str, Any]:
    """Returns the named problem plus the two layout choices the user picks between."""
    measured = template.get("ats_problem")
    fallback = {
        "problem": measured,
        "safe": "Everything else parses fine." if measured else "Nothing in the layout looks risky.",
        "recommend": "safe" if measured else "mirror",
        "model": None,
        "measured": measured,
    }
    facts = (
        f"columns: {template.get('columns')}\n"
        f"section order: {', '.join(template.get('section_order') or []) or 'none detected'}\n"
        f"font: {template.get('font_kind')}\n"
        f"heading to body size ratio: {template.get('heading_ratio')}\n"
        f"date format: {template.get('date_format')}\n"
        f"bullet style: {template.get('bullet_style')}\n"
        f"measured problem: {measured or 'none'}"
    )
    try:
        payload, model = client.complete_json(
            "ats_assess", f"MEASURED FACTS:\n{facts}", system=SYSTEM, max_tokens=600
        )
    except client.LLMUnavailable:
        return fallback
    if not isinstance(payload, dict):
        return fallback
    # A measured fact outranks an opinion. The two-column problem was measured on
    # upload, the model then answered `problem: null`, and the page said "nothing to
    # fix" about a CV the app had already flagged. Measurement wins; the model's
    # wording is kept when it agrees there is something to say.
    problem = (payload.get("problem") or "").strip() or None
    if measured and not problem:
        problem = measured
    return {
        "problem": problem,
        "safe": (payload.get("safe") or "").strip() or fallback["safe"],
        "recommend": payload.get("recommend") if payload.get("recommend") in ("mirror", "safe") else fallback["recommend"],
        "model": model,
        "measured": measured,
    }
