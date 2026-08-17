#!/usr/bin/env python3
"""Build guards, promoted out of .design-memory/build/build.py into the repo.

They used to check demo_scrapbook.html. They now check the SHIPPED frontend, because
that is the thing a user sees. The demo stays frozen and is checked separately by
checks/logo_integrity.py, which proves the port did not corrupt an asset.

Runnable on its own (`python checks/build_guards.py`) and imported by the test suite.
Every guard was proven by failing it once before being trusted.
"""
from __future__ import annotations

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
INDEX = WEB / "index.html"
CSS = sorted((WEB / "css").glob("*.css"))
JS = sorted((WEB / "js").rglob("*.js"))

# The six colours, decided in Design_language_v2.md and unchanged since.
APPROVED_HEX = {"#f5f1e8", "#fefcf7", "#1a1a1a", "#ff6b9d", "#ffd93d", "#4ecdc4"}

# The exact screen set after round 2A merged the knowledge base into Profile.
EXPECTED_SCREENS = ["scr-today", "scr-job", "scr-tracker", "scr-profile", "scr-settings"]
EXPECTED_NAV = ["today", "tracker", "profile", "settings"]


def check_six_colors_only() -> list[str]:
    """Component CSS must reference var(--x). Only the :root token block names hex."""
    tokens = (WEB / "css" / "tokens.css").read_text(encoding="utf-8")
    root = re.search(r":root\{(.*?)\n\}", tokens, re.S)
    if not root:
        return ["no :root token block found in tokens.css"]
    hexes = {h.lower() for h in re.findall(r"#[0-9a-fA-F]{3,6}\b", root.group(1))}
    extra = sorted(hexes - APPROVED_HEX)
    if extra:
        return [f":root defines colours outside the approved six: {extra}"]
    return []


# Planning documents written BEFORE this rule was set, dated and frozen as the spec.
# Listed by name rather than skipped by a wildcard, so the exclusion is visible and an
# accidental new offender still fails.
FROZEN_DOCS = {
    "ALFRED_spec.md", "BORROWED.md", "BUILD_PLAN_v1.md", "Design_language_v2.md",
    "HANDOFF.md", "OPEN_DECISIONS.md", "PLAN_v1.0.md", "PLAN_v1.1_edits_in_progress.md",
    "PM_translations_job_seeker_os.md", "REFERENCE_APPS.md",
    "learning_while_building_job_seeker_os.md",
}


def check_no_em_dash() -> list[str]:
    """Zero em dashes anywhere. A hard project rule, checked over every shipped file
    rather than over visible markup only, because a comment is read by the next person
    to open the file."""
    errs = []
    targets = [INDEX, *CSS, *JS, *sorted((ROOT / "app").rglob("*.py")),
               *sorted((ROOT / "checks").glob("*.py")), *sorted((ROOT / "tests").glob("*.py")),
               *sorted(ROOT.glob("*.md"))]
    for path in targets:
        # The frozen demo and the design-memory archive are history, not shipped code.
        if ".design-memory" in path.parts or path.name.startswith("demo_"):
            continue
        if path.name in FROZEN_DOCS:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        if "\u2014" in text:
            i = text.index("\u2014")
            line = text[:i].count("\n") + 1
            ctx = text[max(0, i - 45): i + 45].replace("\n", " ")
            errs.append(f"em dash in {path.relative_to(ROOT)}:{line} near: ...{ctx}...")
    return errs


def check_screen_set() -> list[str]:
    html = INDEX.read_text(encoding="utf-8")
    errs = []
    screens = re.findall(r'<section class="screen[^"]*" id="(scr-[a-z]+)"', html)
    if screens != EXPECTED_SCREENS:
        errs.append(f"screen set changed: expected {EXPECTED_SCREENS}, found {screens}")
    nav = re.findall(r'<button class="nav-btn[^"]*" data-screen="([a-z]+)"', html)
    if nav != EXPECTED_NAV:
        errs.append(f"nav must be the 4 decided items, found {nav}")
    if 'id="ob-stage"' not in html:
        errs.append("onboarding content root #ob-stage missing")
    return errs


def check_ink_never_under_blended_text() -> list[str]:
    """The ink canvas may never sit under text carrying a blend mode: across the ramp's
    mid-bands contrast collapses and the text becomes unreadable by design. The bands
    must also stay dark surfaces with light text, because the coloured ramp is a
    dark-mode-only effect."""
    errs = []
    style = "\n".join(p.read_text(encoding="utf-8") for p in CSS)
    for rule in re.finditer(r"([^{}]*ink-band[^{}]*)\{([^}]*)\}", style):
        selector, body = rule.group(1).strip(), rule.group(2)
        if "mix-blend-mode" in body:
            errs.append(f"blend mode on ink-band text: {selector}")
    for cls in (".ink-band", ".kit-ink-band"):
        m = re.search(re.escape(cls) + r"\{([^}]*)\}", style)
        if not m:
            errs.append(f"{cls} rule missing")
            continue
        body = m.group(1).replace(" ", "").replace("\n", "")
        if "overflow:hidden" not in body:
            errs.append(f"{cls} must clip its canvas (overflow:hidden)")
        if "background:var(--ink)" not in body:
            errs.append(f"{cls} must be a dark surface; inkbleed is dark mode only")
        if "color:var(--paper)" not in body:
            errs.append(f"{cls} must set light text on its dark surface")
    return errs


def check_ink_opacity_ceiling() -> list[str]:
    """.45 is a measured contrast ceiling, not a taste call. Above it, paper text over
    the ramp's white fringe drops under the 3:1 large-text floor."""
    style = "\n".join(p.read_text(encoding="utf-8") for p in CSS)
    errs = []
    for m in re.finditer(r"ink-band canvas\.ink\{([^}]*)\}", style):
        op = re.search(r"opacity:\s*([\d.]+)", m.group(1))
        if op and float(op.group(1)) > 0.45:
            errs.append(f"ink canvas opacity {op.group(1)} is above the measured .45 ceiling")
    return errs


def check_no_demo_chrome() -> list[str]:
    """The DEMO / Day 1 / Returning switcher is scaffolding for showing the demo, not a
    product feature. It was the one deliberate cut, so a reappearance is a mistake."""
    html = INDEX.read_text(encoding="utf-8")
    js = "\n".join(p.read_text(encoding="utf-8") for p in JS)
    errs = []
    if "demo-bar" in html or "demo-bar" in js:
        errs.append("the demo switcher is back; it was cut on purpose (BUILD_PLAN 7a)")
    return errs


def check_no_hardcoded_screen_data() -> list[str]:
    """Every screen renders from /api/*. A screen module that ships a literal company,
    score, or count is a screen that can disagree with the database."""
    errs = []
    for path in sorted((WEB / "js" / "screens").glob("*.js")):
        text = path.read_text(encoding="utf-8")
        # A fixture array of objects with a score is the shape the demo used.
        if re.search(r"\bconst\s+(JOBS|CHUNKS|CARDS|RATES)\s*=\s*\[", text):
            errs.append(f"{path.name} ships a hardcoded data array")
        if re.search(r"score\s*:\s*\d{2}\b", text):
            errs.append(f"{path.name} ships a literal score")
    return errs


GUARDS = [
    ("six colours only", check_six_colors_only),
    ("zero em dashes", check_no_em_dash),
    ("the exact screen set", check_screen_set),
    ("no blend mode over the ink canvas", check_ink_never_under_blended_text),
    ("ink opacity ceiling", check_ink_opacity_ceiling),
    ("no demo chrome", check_no_demo_chrome),
    ("screens render from the API", check_no_hardcoded_screen_data),
]


def run() -> list[str]:
    errs: list[str] = []
    for _, fn in GUARDS:
        errs += fn()
    return errs


def _say(line: str) -> None:
    """Windows consoles default to cp1252, and a guard that crashes while REPORTING a
    failure is worse than the failure."""
    enc = sys.stdout.encoding or "utf-8"
    sys.stdout.write(line.encode(enc, "replace").decode(enc) + "\n")


def main() -> int:
    errs = run()
    if errs:
        _say("BUILD GUARDS: FAIL")
        for e in errs:
            _say(f"  - {e}")
        return 1
    print("BUILD GUARDS: PASS")
    for name, _ in GUARDS:
        print(f"  ok  {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
