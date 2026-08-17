"""Upload a CV: read it, learn its layout, propose chunks, let the user review.

Nothing is saved to the knowledge base until the user confirms. The demo's onboarding
step 2 is the specification: parse, show rows with a remove button, then "Save 3
chunks, next".

What we mirror from their layout is scoped honestly (BUILD_PLAN section 7d): section
order and names, one column or two, serif or sans and the heading ratio, date format,
bullet style. Not pixels.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.ai import client, parse as ai_parse
from app.config import get_settings
from app.db.models import ResumeTemplate
from app.services import audit, profile as profile_svc, scoring_svc

MAX_BYTES = 8 * 1024 * 1024
ALLOWED = {".pdf", ".docx", ".txt", ".md"}

SECTION_WORDS = [
    "summary", "profile", "objective", "experience", "work experience",
    "professional experience", "employment", "projects", "education", "skills",
    "technical skills", "certifications", "achievements", "awards", "publications",
    "volunteer", "interests", "languages",
]

_DATE_PATTERNS = [
    (r"\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{4}\b", "MMM YYYY"),
    (r"\b\d{2}/\d{4}\b", "MM/YYYY"),
    (r"\b\d{4}\s*(?:-|–|\u2014|to)\s*\d{4}\b", "YYYY-YYYY"),
    (r"\b\d{2}-\d{2}-\d{4}\b", "DD-MM-YYYY"),
]

_BULLET_CHARS = {"•": "dot", "·": "middot", "-": "dash", "–": "endash", "▪": "square", "‣": "triangle", "*": "star"}


class UnreadableFile(ValueError):
    pass


def extract_text(filename: str, data: bytes) -> tuple[str, list[dict[str, Any]]]:
    """Returns (text, words). `words` carries x positions from pdfplumber so the column
    count is measured rather than assumed."""
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED:
        raise UnreadableFile(f"We read pdf, docx, txt and md. That one is {ext or 'unnamed'}.")
    if len(data) > MAX_BYTES:
        raise UnreadableFile("That file is over 8MB, which is far bigger than any CV needs to be.")

    if ext in (".txt", ".md"):
        return data.decode("utf-8", "replace"), []

    if ext == ".docx":
        import io

        try:
            import docx  # type: ignore
        except Exception as exc:
            raise UnreadableFile(f"Reading .docx needs python-docx. ({exc})")
        doc = docx.Document(io.BytesIO(data))
        lines = [p.text for p in doc.paragraphs]
        for table in doc.tables:
            for row in table.rows:
                lines.append("\t".join(c.text for c in row.cells))
        return "\n".join(lines), []

    import io

    try:
        import pdfplumber  # type: ignore
    except Exception as exc:
        raise UnreadableFile(f"Reading .pdf needs pdfplumber. ({exc})")
    text_parts: list[str] = []
    words: list[dict[str, Any]] = []
    try:
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            for page in pdf.pages[:6]:
                text_parts.append(page.extract_text() or "")
                for w in page.extract_words(extra_attrs=["fontname", "size"]) or []:
                    words.append(
                        {
                            "text": w.get("text", ""),
                            "x0": float(w.get("x0", 0)),
                            "top": float(w.get("top", 0)),
                            "font": str(w.get("fontname", "")),
                            "size": float(w.get("size", 0)),
                            "page_width": float(page.width or 612),
                        }
                    )
    except Exception as exc:
        raise UnreadableFile(f"That PDF could not be read ({exc.__class__.__name__}).")
    return "\n".join(text_parts), words


def learn_template(text: str, words: list[dict[str, Any]]) -> dict[str, Any]:
    """Deterministic. Everything here is measured from the file."""
    lines = [l.strip() for l in (text or "").splitlines()]
    order: list[str] = []
    for line in lines:
        low = re.sub(r"[^a-z ]", "", line.lower()).strip()
        if not low or len(low) > 40:
            continue
        for w in SECTION_WORDS:
            if low == w or low.startswith(w):
                name = line.strip()
                if name not in order:
                    order.append(name)
                break

    columns, ats_problem = _columns(words)

    fonts = [w["font"] for w in words if w.get("font")]
    serif = sum(1 for f in fonts if re.search(r"times|georgia|garamond|serif|minion|cambria", f, re.I))
    font_kind = "serif" if fonts and serif > len(fonts) / 2 else "sans"

    sizes = sorted({round(w["size"], 1) for w in words if w.get("size")})
    body = sizes[len(sizes) // 2] if sizes else 10.0
    heading = sizes[-1] if sizes else 13.0
    ratio = round(heading / body, 2) if body else 1.3

    date_format = "MMM YYYY"
    for pattern, label in _DATE_PATTERNS:
        if re.search(pattern, text or ""):
            date_format = label
            break

    counts: dict[str, int] = {}
    for line in lines:
        if line[:1] in _BULLET_CHARS:
            counts[_BULLET_CHARS[line[0]]] = counts.get(_BULLET_CHARS[line[0]], 0) + 1
    bullet_style = max(counts, key=counts.get) if counts else "dot"

    return {
        "section_order": order,
        "columns": columns,
        "font_kind": font_kind,
        "heading_ratio": ratio,
        "date_format": date_format,
        "bullet_style": bullet_style,
        "ats_problem": ats_problem,
    }


def _columns(words: list[dict[str, Any]]) -> tuple[int, str | None]:
    """Two columns is the single most common ATS failure: parsers read the second
    column as a separate job. We measure it instead of asking a model."""
    if not words:
        return 1, None
    page_w = words[0].get("page_width") or 612
    mid = page_w / 2
    left = sum(1 for w in words if w["x0"] < mid * 0.75)
    right = sum(1 for w in words if w["x0"] > mid * 1.05)
    if right < 12 or left == 0:
        return 1, None
    if right / max(left, 1) < 0.18:
        return 1, None
    # There is a real second column. Is it the DATES column, which is the ATS problem
    # the demo names, or a genuine sidebar?
    right_words = [w["text"] for w in words if w["x0"] > mid * 1.05]
    dated = sum(1 for t in right_words if re.search(r"\b(19|20)\d{2}\b", t))
    if dated >= 3 and dated / max(len(right_words), 1) > 0.10:
        return (
            2,
            "Your dates sit in a second column, and parsers read that column as a separate job. "
            "Everything else parses fine.",
        )
    return 2, (
        "Your CV is two columns. Many parsers flatten the two into one stream, which scrambles the order."
    )


def ingest(db: Session, user_id: str, filename: str, data: bytes) -> dict[str, Any]:
    """Store the file, learn the layout, and propose chunks. Nothing enters the
    knowledge base until confirm()."""
    text, words = extract_text(filename, data)
    if not text.strip():
        raise UnreadableFile(
            "That file had no readable text. If it is a scan, export a text PDF and try again."
        )

    s = get_settings()
    s.ensure_dirs()
    digest = hashlib.sha1(data).hexdigest()[:12]
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", filename)[:80]
    path = s.files_dir / f"{digest}_{safe}"
    path.write_bytes(data)

    learned = learn_template(text, words)
    tpl = ResumeTemplate(
        user_id=user_id,
        filename=filename,
        path=str(path),
        raw_text=text[:60000],
        **learned,
    )
    db.add(tpl)
    db.flush()
    audit.record(
        db, user_id, "resume.upload", subject=f"template:{tpl.id}",
        detail={"filename": filename, "columns": learned["columns"], "sections": learned["section_order"]},
    )

    proposed: list[dict[str, Any]] = []
    dropped: list[dict[str, Any]] = []
    offered = 0
    note = ""
    model_used = None
    try:
        result = ai_parse.parse_cv(text)
        proposed, dropped, model_used = result["chunks"], result["dropped"], result["model"]
        offered = result["offered"]
        # The cap again, on the way out. parse_cv already slices, and this is the value
        # the screen renders, so it is the one that has to be right.
        proposed = proposed[: ai_parse.MAX_FETCHED_CHUNKS]
    except client.LLMUnavailable as exc:
        note = (
            f"{exc} The file is saved and its layout is learned. "
            "You can add chunks by hand in the meantime."
        )
    except ValueError as exc:
        note = str(exc)

    # Zero chunks and no explanation is the one outcome the screen cannot render. It
    # happened for real: the model answered in its own key names and every chunk was
    # discarded in silence. Whatever the cause, the page now gets a sentence.
    if not proposed and not note:
        note = "Could not read any facts from that file. Try again, or add chunks below."

    return {
        "template": profile_svc.template_dict(db, user_id, tpl),
        "proposed": proposed,
        "dropped": dropped,
        "note": note,
        # Only what the CAP removed. Facts dropped for carrying an invented number are
        # reported separately in `dropped`, and counting them here would blame the cap
        # for someone else's work.
        "capped": max(0, offered - ai_parse.MAX_FETCHED_CHUNKS),
        "max_chunks": ai_parse.MAX_FETCHED_CHUNKS,
        "model": model_used,
    }


def confirm(db: Session, user_id: str, template_id: int, chunks: list[dict[str, Any]]) -> dict[str, Any]:
    """Save the chunks the user kept. This is the only path into the knowledge base
    from a file."""
    tpl = db.get(ResumeTemplate, template_id)
    if tpl is None or tpl.user_id != user_id:
        raise LookupError("That upload is no longer here. Upload the file again.")
    saved = []
    # The cap is enforced here too, because the request body is the one input a screen
    # does not control. Ten per upload, whatever arrives. Typing chunks by hand goes
    # through add_chunk and is not capped.
    for c in chunks[: ai_parse.MAX_FETCHED_CHUNKS]:
        title = str(c.get("title") or "").strip()
        if not title:
            continue
        saved.append(
            profile_svc.add_chunk(
                db,
                user_id,
                title=title,
                body=str(c.get("body") or ""),
                tech=str(c.get("tech") or ""),
                kind=c.get("kind") if c.get("kind") in profile_svc.CHUNK_KINDS else "work",
                origin="upload",
                origin_ref=tpl.filename,
            )
        )
    scoring_svc.rescore_needed(db, user_id)
    return {
        "saved": len(saved),
        "chunks": [profile_svc.chunk_dict(c) for c in saved],
        "total": profile_svc.count_chunks(db, user_id),
    }
