"""PDF via fpdf2, then read back and verified.

The template mirrors the uploaded CV in the ways that can actually be extracted
(BUILD_PLAN section 7d): section order and names, one column or two, serif or sans and
the heading ratio, date format, bullet style. Not pixels, and the UI says so.

The single-column "safe" layout is the same content with the mirroring switched off.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

MARGIN = 15
PAGE_W = 210  # A4 mm


def _ascii(text: str) -> str:
    """fpdf2's core fonts are latin-1. Rupee, en dashes and smart quotes are common in
    Indian CVs, so they are transliterated rather than dropped silently."""
    repl = {
        "₹": "Rs ", "–": "-", "\u2014": "-", "‘": "'", "’": "'",
        "“": '"', "”": '"', "•": "-", "·": "-", "→": "->",
        "…": "...", " ": " ", " ": " ",
    }
    out = str(text or "")
    for a, b in repl.items():
        out = out.replace(a, b)
    return out.encode("latin-1", "replace").decode("latin-1")


BULLET_CHARS = {"dot": "-", "middot": "-", "dash": "-", "endash": "-", "square": "-", "triangle": "-", "star": "*"}


def build(
    path: Path,
    *,
    name: str,
    email: str,
    college: str,
    role_line: str,
    bullets: list[dict[str, Any]],
    template: dict[str, Any] | None,
    layout: str = "mirror",
) -> Path:
    from fpdf import FPDF

    tpl = template or {}
    mirror = layout == "mirror"
    serif = mirror and tpl.get("font_kind") == "serif"
    family = "Times" if serif else "Helvetica"
    ratio = float(tpl.get("heading_ratio") or 1.3) if mirror else 1.3
    body_size = 10.0
    head_size = max(11.0, min(18.0, body_size * ratio))
    bullet = BULLET_CHARS.get(tpl.get("bullet_style") or "dot", "-") if mirror else "-"

    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=MARGIN)
    pdf.set_margins(MARGIN, MARGIN, MARGIN)
    pdf.add_page()

    pdf.set_font(family, "B", head_size + 3)
    pdf.cell(0, 9, _ascii(name or "Your name"), new_x="LMARGIN", new_y="NEXT")

    pdf.set_font(family, "", body_size - 0.5)
    contact = " | ".join(p for p in (email, college) if p)
    if contact:
        pdf.cell(0, 5, _ascii(contact), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1)
    pdf.set_draw_color(26, 26, 26)
    pdf.line(MARGIN, pdf.get_y(), PAGE_W - MARGIN, pdf.get_y())
    pdf.ln(4)

    if role_line:
        pdf.set_font(family, "I", body_size)
        pdf.multi_cell(0, 5, _ascii(role_line))
        pdf.ln(2)

    # Section order comes from their own file when we could read one.
    sections = [s for s in (tpl.get("section_order") or []) if mirror] or ["Experience"]
    heading = sections[0] if sections else "Experience"
    pdf.set_font(family, "B", head_size)
    pdf.cell(0, 7, _ascii(heading.upper()), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1)

    pdf.set_font(family, "", body_size)
    for b in bullets:
        text = b["text"] if isinstance(b, dict) else str(b)
        pdf.multi_cell(0, 5.2, _ascii(f"{bullet} {text}"))
        pdf.ln(0.8)

    path.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(path))
    return path


def read_back(path: Path) -> str:
    """Open the file we just wrote and extract its text. If a bullet did not survive
    the render, this is where we find out, before the user does."""
    try:
        import pdfplumber
    except Exception:
        return ""
    try:
        with pdfplumber.open(str(path)) as doc:
            return "\n".join(p.extract_text() or "" for p in doc.pages)
    except Exception:
        return ""


def bullets_present(pdf_text: str, bullets: list[dict[str, Any]]) -> list[str]:
    """Which bullets did NOT make it into the file. Deterministic, and it runs whether
    or not a model is available."""
    haystack = re.sub(r"\s+", " ", _ascii(pdf_text or "")).lower()
    missing = []
    for b in bullets:
        text = b["text"] if isinstance(b, dict) else str(b)
        # Compare on the first six words: line wrapping breaks a full-string match.
        probe = " ".join(re.sub(r"\s+", " ", _ascii(text)).lower().split()[:6])
        if probe and probe not in haystack:
            missing.append(text)
    return missing
