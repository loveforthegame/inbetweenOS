"""Reading the shape of the CV somebody uploaded.

This is a copying job, not a writing job. The model is given the text of their file and
asked which sections it has, in which order, and inside the experience section which
company, which role, which dates. Every string it returns has to appear in the file, and
`services/cv_doc.py` throws away anything that does not. That is why the prompt says copy
rather than summarise: a reworded line is a line we have to delete.

Why this exists: the generated CV used to be a name, a contact line, one heading and a
list of bullets. The person's education, skills, employers and dates were all in the file
we had read, and none of them reached the page.
"""
from __future__ import annotations

from typing import Any

from app.ai import client

# Section kinds we know what to do with. Anything else is "other" and passes through
# unchanged, which is the safe answer for a section nobody anticipated.
KINDS = ("summary", "experience", "education", "skills", "projects", "other")

SYSTEM = """You read a CV and return its structure. You copy text. You never write text.

Rules you may not break:
- Every string you return must be copied from the CV, character for character. Never
  reword, never tidy, never expand an abbreviation, never fix a typo.
- Keep the sections in the order they appear in the file, with the person's own heading
  names. "WORK HISTORY" stays "WORK HISTORY".
- Inside experience, one entry per job. Copy the company, the job title, the dates and
  the place exactly as written. If one of them is not in the file, use an empty string.
- Bullet lines belong to the entry above them. Copy each line whole, without its bullet
  character.
- A section that is not experience keeps its lines as they are, in order.
- Do not invent a section that is not there. Do not merge two sections into one.

kind is one of: summary, experience, education, skills, projects, other.

Return JSON:
{"sections": [
  {"name": "EXPERIENCE", "kind": "experience", "lines": [],
   "entries": [{"org": "", "role": "", "dates": "", "location": "", "lines": ["", ""]}]},
  {"name": "EDUCATION", "kind": "education", "lines": ["..."], "entries": []}
]}"""


def read(text: str) -> dict[str, Any]:
    """Structure for one CV. Raises client.LLMUnavailable when Claude cannot be reached,
    which the caller answers with the deterministic fallback rather than an error."""
    if not (text or "").strip():
        raise ValueError("There is no text in that file to read.")
    payload, model = client.complete_json(
        "cv_structure",
        "THE CV:\n" + text[:20000],
        system=SYSTEM,
        max_tokens=6000,
    )
    sections = payload.get("sections") if isinstance(payload, dict) else payload
    if not isinstance(sections, list) or not sections:
        raise client.LLMUnavailable("The model did not return any sections for that CV.")
    return {"sections": sections, "model": model}
