"""The uploaded CV as a document: its sections, and its jobs with their dates.

Two rules hold this together.

1. **Nothing here is written, only copied.** Every string the model returns is checked
   against the text of the user's own file, and anything that is not in there is thrown
   away. A CV is the one document where a helpful rewording is a lie.
2. **A missing model is not a missing CV.** If Claude cannot be reached, the sections are
   split out of the file by their own headings, deterministically. Fewer details, same
   order, no invention.

The result is cached on the template row, so a CV is read once per upload rather than
once per job.
"""
from __future__ import annotations

import re
from typing import Any

from sqlalchemy.orm import Session

from app.ai import client, cv_structure
from app.db.models import ResumeTemplate

# Caps. A CV with 40 sections is a parse gone wrong, not a long career.
MAX_SECTIONS = 14
MAX_ENTRIES = 10
MAX_LINES = 16
# How many words of a line have to match the file for the line to count as copied. The
# extractor rewraps text, so a whole string match fails on a line that wrapped.
PROBE_WORDS = 7

HEADING_KINDS = [
    ("summary", ("summary", "profile", "objective", "about")),
    ("experience", ("experience", "employment", "work history", "career")),
    ("education", ("education", "academic")),
    ("skills", ("skills", "tools", "technologies", "expertise")),
    ("projects", ("projects", "portfolio", "case studies")),
]


def _norm(text: str) -> str:
    """Punctuation out first, THEN the spaces collapsed.

    The other order leaves two spaces wherever a comma was, so "narrative, values"
    never matched "narrative values" and every line with a comma in it was thrown away
    as invented. On a real CV that was most of them.
    """
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]+", " ", (text or "").lower())).strip()


def _in_file(needle: str, haystack: str) -> bool:
    """Is this string actually in their CV? Compared on the first few words, because a
    PDF extractor rewraps lines and a whole string match would reject true text."""
    n = _norm(needle)
    if not n:
        return False
    words = n.split()
    probe = " ".join(words[:PROBE_WORDS])
    return probe in haystack


def kind_of(name: str) -> str:
    low = _norm(name)
    for kind, words in HEADING_KINDS:
        if any(w in low for w in words):
            return kind
    return "other"


def verify(structure: dict[str, Any], raw_text: str) -> tuple[dict[str, Any], int]:
    """Keep only what is really in the file. Returns (structure, how many strings went).

    The model is asked to copy. This is the code that decides whether it did.
    """
    haystack = _norm(raw_text)
    dropped = 0
    out: list[dict[str, Any]] = []
    for section in (structure.get("sections") or [])[:MAX_SECTIONS]:
        if not isinstance(section, dict):
            continue
        name = str(section.get("name") or "").strip()
        if not name or not _in_file(name, haystack):
            dropped += 1
            continue
        kind = str(section.get("kind") or "").strip().lower()
        if kind not in cv_structure.KINDS:
            kind = kind_of(name)
        lines, gone = _keep_lines(section.get("lines"), haystack)
        dropped += gone
        entries: list[dict[str, Any]] = []
        for entry in (section.get("entries") or [])[:MAX_ENTRIES]:
            if not isinstance(entry, dict):
                continue
            kept: dict[str, Any] = {}
            for field in ("org", "role", "dates", "location"):
                value = str(entry.get(field) or "").strip()
                if value and _in_file(value, haystack):
                    kept[field] = value
                elif value:
                    dropped += 1
                    kept[field] = ""
                else:
                    kept[field] = ""
            if not kept["org"] and not kept["role"]:
                # An entry with neither a company nor a job title is not an entry.
                dropped += 1
                continue
            kept["lines"], gone = _keep_lines(entry.get("lines"), haystack)
            dropped += gone
            entries.append(kept)
        out.append({"name": name, "kind": kind, "lines": lines, "entries": entries})
    return {"sections": out}, dropped


def _keep_lines(lines: Any, haystack: str) -> tuple[list[str], int]:
    kept: list[str] = []
    dropped = 0
    for line in (lines or [])[:MAX_LINES]:
        text = str(line or "").strip()
        if not text:
            continue
        if _in_file(text, haystack):
            kept.append(text)
        else:
            dropped += 1
    return kept, dropped


# --------------------------------------------------------------- the deterministic read


def from_headings(raw_text: str, section_order: list[str] | None = None) -> dict[str, Any]:
    """Split the file by its own headings, with no model at all.

    Used when Claude cannot be reached. It cannot tell one job from the next, so the
    experience section keeps its lines and no entries, and the page says as much.
    """
    heads = {_norm(h): h.strip() for h in (section_order or []) if h and h.strip()}
    sections: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    for raw_line in (raw_text or "").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        key = _norm(line)
        # A heading is one their upload already recognised, or a short line that is
        # nothing but a section word. Anything else is content.
        is_heading = key in heads or (len(key) <= 30 and kind_of(key) != "other")
        if is_heading:
            current = {"name": heads.get(key, line), "kind": kind_of(line), "lines": [], "entries": []}
            sections.append(current)
            continue
        if current is not None and len(current["lines"]) < MAX_LINES:
            current["lines"].append(re.sub(r"^[-•·▪‣*]\s*", "", line))
    return {"sections": sections[:MAX_SECTIONS]}


# --------------------------------------------------------------------------- the cache


def ensure(db: Session, tpl: ResumeTemplate | None) -> dict[str, Any]:
    """The structure for this template, read once and kept.

    An empty structure is a real answer: it means nobody has uploaded a CV, and the
    generated page falls back to one experience section of its own.
    """
    if tpl is None:
        return {"sections": []}
    stored = tpl.structure or {}
    if stored.get("sections"):
        return stored
    text = tpl.raw_text or ""
    try:
        read = cv_structure.read(text)
        verified, dropped = verify(read, text)
        verified["source"] = "read from your file"
        verified["dropped"] = dropped
        verified["model"] = read.get("model")
    except (client.LLMUnavailable, ValueError):
        verified = from_headings(text, list(tpl.section_order or []))
        verified["source"] = "split by the headings in your file"
        verified["dropped"] = 0
    tpl.structure = verified
    db.flush()
    return verified


def experience(structure: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Every job in the CV, newest first, in the order they were written."""
    out: list[dict[str, Any]] = []
    for section in (structure or {}).get("sections") or []:
        if section.get("kind") != "experience":
            continue
        out.extend(section.get("entries") or [])
    return out


def label(entry: dict[str, Any]) -> str:
    parts = [entry.get("role") or "", entry.get("org") or ""]
    return ", ".join(p for p in parts if p) or "a role on your CV"


def compose(
    structure: dict[str, Any] | None, bullets: list[dict[str, Any]], *, layout: str = "mirror"
) -> list[dict[str, Any]]:
    """The page, ready to render: their sections in their order, with the new bullets
    under the jobs they belong to.

    Bullets carry the index of the entry they were written for. Anything without one, or
    written when there was no CV to read, becomes a plain experience section so a line is
    never dropped just because the structure is thin.
    """
    sections = list((structure or {}).get("sections") or [])
    by_entry: dict[int, list[dict[str, Any]]] = {}
    loose: list[dict[str, Any]] = []
    for i, stored in enumerate(bullets or []):
        # `i` is the line's position in the stored list, which is what steering one line
        # is addressed by. Grouping them for the page must not lose it.
        b = {**stored, "i": i}
        idx = b.get("entry")
        if isinstance(idx, int):
            by_entry.setdefault(idx, []).append(b)
        else:
            loose.append(b)

    out: list[dict[str, Any]] = []
    seen = 0
    for section in sections:
        kind = section.get("kind")
        if kind != "experience":
            # Their own words, straight through. Education and skills are facts they
            # wrote about themselves, and nothing here improves them.
            out.append({
                "name": section.get("name") or "",
                "kind": kind or "other",
                "lines": list(section.get("lines") or []),
                "entries": [],
            })
            continue
        entries = []
        for entry in section.get("entries") or []:
            mine = by_entry.get(seen, [])
            seen += 1
            entries.append({
                "org": entry.get("org") or "",
                "role": entry.get("role") or "",
                "dates": entry.get("dates") or "",
                "location": entry.get("location") or "",
                "bullets": mine,
                # What their file said, kept so the screen can show what changed.
                "was": list(entry.get("lines") or []),
            })
        out.append({
            "name": section.get("name") or "Experience",
            "kind": "experience",
            "lines": list(section.get("lines") or []),
            "entries": entries,
        })

    if loose or not out:
        out.append({
            "name": "Experience",
            "kind": "experience",
            "lines": [],
            "entries": [{"org": "", "role": "", "dates": "", "location": "",
                         "bullets": loose, "was": []}],
        })
    if layout == "safe":
        # The single column copy uses the standard heading names parsers expect. Their
        # own words are kept everywhere else.
        standard = {"summary": "Summary", "experience": "Experience", "education": "Education",
                    "skills": "Skills", "projects": "Projects"}
        for section in out:
            section["name"] = standard.get(section["kind"], section["name"])
    return out
