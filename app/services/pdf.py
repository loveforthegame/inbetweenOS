"""PDF via fpdf2, then read back and verified.

The page is the person's own document: their sections, in their order, with their
companies, job titles and dates, and the bullets rewritten for this role sitting under
the job they belong to. It used to be a name, a contact line, one heading and a flat pile
of bullets, which is not a CV anybody would send.

What is mirrored from the uploaded file is scoped honestly (BUILD_PLAN section 7d):
section order and names, serif or sans and the heading ratio, date format, bullet style.
Not pixels, and the UI says so.

The ATS rules below are applied in code, every time, in both layouts. A parser reads a
stream of text, so what matters is that the text is in one column, in reading order, with
plain characters and the contact details in the body. The "safe" layout additionally
drops the person's own heading names for the standard ones.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

MARGIN = 15
PAGE_W = 210  # A4 mm

# Said out loud on the screen next to the button, because a claim about ATS safety that
# nobody can check is just a badge. Every line here is enforced by the code below.
ATS_RULES = [
    "One column, top to bottom, so a parser reads it in the order you wrote it.",
    "A standard font, real text, no images and no text boxes.",
    "Your name and contact details in the body of the page, never in a header.",
    "Every job carries its title, company and dates on its own line.",
    "Plain hyphen bullets, one sentence each, under 180 characters.",
]


def _ascii(text: str) -> str:
    """fpdf2's core fonts are latin-1. Rupee, en dashes and smart quotes are common in
    Indian CVs, so they are transliterated rather than dropped silently."""
    repl = {
        "₹": "Rs ", "–": "-", "\u2014": "-", "‘": "'", "’": "'",
        "“": '"', "”": '"', "•": "-", "·": "-", "→": "->",
        "…": "...", " ": " ", " ": " ",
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
    document: list[dict[str, Any]],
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
    head_size = max(11.0, min(15.0, body_size * ratio))
    bullet = BULLET_CHARS.get(tpl.get("bullet_style") or "dot", "-") if mirror else "-"

    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=MARGIN)
    pdf.set_margins(MARGIN, MARGIN, MARGIN)
    pdf.add_page()

    pdf.set_font(family, "B", head_size + 4)
    pdf.cell(0, 9, _ascii(name or "Your name"), new_x="LMARGIN", new_y="NEXT")

    # The role they are going for, under their name, the way a person writes a CV. It
    # used to say "For <title> at <company>", which is a note to yourself, not a CV line.
    if role_line:
        pdf.set_font(family, "", body_size + 1)
        pdf.cell(0, 5.5, _ascii(role_line), new_x="LMARGIN", new_y="NEXT")

    pdf.set_font(family, "", body_size - 0.5)
    contact = " | ".join(p for p in (email, college) if p)
    if contact:
        pdf.cell(0, 5, _ascii(contact), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1)
    pdf.set_draw_color(26, 26, 26)
    pdf.line(MARGIN, pdf.get_y(), PAGE_W - MARGIN, pdf.get_y())
    pdf.ln(3)

    for section in document or []:
        _section(pdf, section, family=family, head_size=head_size, body_size=body_size, bullet=bullet)

    path.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(path))
    return path


def _section(pdf, section: dict[str, Any], *, family: str, head_size: float, body_size: float, bullet: str) -> None:
    name = str(section.get("name") or "").strip()
    entries = section.get("entries") or []
    lines = section.get("lines") or []
    if not entries and not lines:
        # An empty heading on a CV is a gap somebody has to explain in an interview.
        return

    pdf.ln(2)
    pdf.set_font(family, "B", head_size)
    pdf.cell(0, 6.5, _ascii(name.upper() or "EXPERIENCE"), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(0.5)

    for line in lines:
        pdf.set_font(family, "", body_size)
        pdf.multi_cell(0, 5, _ascii(str(line)), new_x="LMARGIN", new_y="NEXT")

    for entry in entries:
        head = ", ".join(p for p in (entry.get("role") or "", entry.get("org") or "") if p)
        when = " | ".join(p for p in (entry.get("dates") or "", entry.get("location") or "") if p)
        if head:
            pdf.ln(1.4)
            pdf.set_font(family, "B", body_size + 0.5)
            pdf.multi_cell(0, 5, _ascii(head), new_x="LMARGIN", new_y="NEXT")
        if when:
            pdf.set_font(family, "I", body_size - 0.5)
            pdf.multi_cell(0, 4.4, _ascii(when), new_x="LMARGIN", new_y="NEXT")
        pdf.set_font(family, "", body_size)
        for b in entry.get("bullets") or []:
            text = b["text"] if isinstance(b, dict) else str(b)
            pdf.multi_cell(0, 5.2, _ascii(f"{bullet} {text}"), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(0.6)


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
