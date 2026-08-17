#!/usr/bin/env python3
"""checks/logo_integrity.py

Catches base64 logo assets getting silently corrupted, a handful of characters flipped
or the tail truncated, while a large file is written by hand. It happened on round 1's
first build (cred, gmail and naukri had single-character substitutions, postman was
truncated by four) and a bug that happens twice becomes a check.

Promoted out of .design-memory/checks/ and repointed at the SHIPPED asset. The
reference is still demo_v0.html, the locked source of truth for these embedded images,
so this now proves that the split out of the demo carried them across byte for byte.
"""
from __future__ import annotations

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "demo_v0.html"
TARGET = ROOT / "web" / "js" / "assets" / "logos.js"


def get_logos(path: pathlib.Path) -> dict[str, str] | None:
    text = path.read_text(encoding="utf-8")
    m = re.search(r"LOGOS\s*=\s*\{(.*?)\n\};", text, re.S)
    if not m:
        return None
    return dict(re.findall(r"(\w+):'data:image/png;base64,([^']+)'", m.group(1)))


def run() -> list[str]:
    ref = get_logos(REFERENCE)
    new = get_logos(TARGET)
    if ref is None:
        return [f"could not find the LOGOS object in {REFERENCE.name}"]
    if new is None:
        return [f"could not find the LOGOS object in {TARGET.name}"]
    errs = []
    for k, v in ref.items():
        if k not in new:
            errs.append(f"logo '{k}' missing from {TARGET.name}")
        elif new[k] != v:
            errs.append(f"logo '{k}' corrupted: reference len {len(v)} vs current len {len(new[k])}")
    extra = set(new) - set(ref)
    if extra:
        errs.append(f"unexpected extra logo keys not in the reference: {sorted(extra)}")
    return errs


def main() -> int:
    errs = run()
    if errs:
        print("LOGO INTEGRITY CHECK: FAIL")
        for e in errs:
            print(f"  - {e}")
        return 1
    print(f"LOGO INTEGRITY CHECK: PASS ({len(get_logos(REFERENCE))} logos byte-exact)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
