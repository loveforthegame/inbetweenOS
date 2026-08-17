#!/usr/bin/env python3
"""Prove each build guard by failing it once, then put the file back.

The verification standard from the design rounds: a guard you have never seen fail is
a guard you are trusting, not one you have checked. This applies a real mutation to a
real file, runs the guard, asserts it goes red, and restores the file byte for byte.

    python checks/prove_guards.py

It restores in a `finally`, so an interrupted run still leaves the tree clean. It also
verifies the restore by hash before reporting success.
"""
from __future__ import annotations

import hashlib
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from checks import build_guards  # noqa: E402

WEB = ROOT / "web"

# Built from its code point, because this file is itself scanned by the guard it is
# proving. Writing the character here would make the prover the first offender.
EM_DASH = chr(0x2014)

# (guard name, file to mutate, find, replace)
MUTATIONS = [
    (
        "six colours only",
        WEB / "css" / "tokens.css",
        "--pink:#ff6b9d;",
        "--pink:#e91e63;",
        build_guards.check_six_colors_only,
    ),
    (
        "zero em dashes",
        WEB / "js" / "api.js",
        "// Every call to the backend goes through here.",
        f"// Every call to the backend goes through here {EM_DASH} one place.",
        build_guards.check_no_em_dash,
    ),
    (
        "the exact screen set",
        WEB / "index.html",
        '<section class="screen" id="scr-tracker"></section>',
        "",
        build_guards.check_screen_set,
    ),
    (
        "no blend mode over the ink canvas",
        WEB / "css" / "screens.css",
        ".ink-band h2{position:relative;z-index:2;",
        ".ink-band h2{mix-blend-mode:difference;position:relative;z-index:2;",
        build_guards.check_ink_never_under_blended_text,
    ),
    (
        "ink opacity ceiling",
        WEB / "css" / "screens.css",
        ".ink-band canvas.ink{position:absolute;inset:0;width:100%;height:100%;z-index:1;pointer-events:none;opacity:.45}",
        ".ink-band canvas.ink{position:absolute;inset:0;width:100%;height:100%;z-index:1;pointer-events:none;opacity:.75}",
        build_guards.check_ink_opacity_ceiling,
    ),
    (
        "no demo chrome",
        WEB / "index.html",
        "</body>",
        '<div id="demo-bar"><button>Day 1</button></div>\n</body>',
        build_guards.check_no_demo_chrome,
    ),
    (
        "screens render from the API",
        WEB / "js" / "screens" / "today.js",
        "let data = null;",
        "let data = null;\nconst JOBS = [{ title: 'PM', score: 87 }];",
        build_guards.check_no_hardcoded_screen_data,
    ),
]


def digest(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prove(name, path, find, replace, guard) -> tuple[bool, str]:
    original = path.read_bytes()
    before = hashlib.sha256(original).hexdigest()
    text = original.decode("utf-8")
    if find not in text:
        return False, f"the mutation target is not in {path.name}; the guard was NOT proven"
    try:
        clean = guard()
        if clean:
            return False, f"the guard is already failing before the mutation: {clean}"
        path.write_text(text.replace(find, replace, 1), encoding="utf-8")
        broken = guard()
        if not broken:
            return False, "the mutation did not trip the guard, so the guard does not work"
        return True, broken[0]
    finally:
        path.write_bytes(original)
        if digest(path) != before:
            raise SystemExit(f"FATAL: {path} was not restored cleanly")


def main() -> int:
    say = build_guards._say
    ok = True
    say("PROVING EACH GUARD BY FAILING IT ONCE")
    for name, path, find, replace, guard in MUTATIONS:
        passed, detail = prove(name, path, find, replace, guard)
        mark = "ok  " if passed else "FAIL"
        say(f"  {mark} {name}")
        say(f"       caught: {detail}" if passed else f"       {detail}")
        ok = ok and passed
    residual = build_guards.run()
    if residual:
        say("  FAIL the tree was not restored; guards now report:")
        for e in residual:
            say(f"       - {e}")
        ok = False
    say("ALL GUARDS PROVEN" if ok else "SOME GUARDS ARE NOT PROVEN")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
