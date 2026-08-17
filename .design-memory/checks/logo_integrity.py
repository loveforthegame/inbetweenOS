#!/usr/bin/env python3
"""checks/logo_integrity.py — catches: base64 logo assets getting silently
corrupted (a handful of characters flipped, or truncated) during a large
hand-authored Write of demo_scrapbook.html. Happened on round 1's first build
(cred/gmail/naukri had single-char substitutions, postman was truncated by 4
chars) -- a bug that happens twice becomes a check, per verification.md.

Compares every LOGOS entry in demo_scrapbook.html against the byte-exact
value in demo_v0.html (the locked reference, source of truth for these
embedded assets). Any mismatch is a hard fail.
"""
import re, sys, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
REFERENCE = ROOT / "demo_v0.html"
TARGET = ROOT / "demo_scrapbook.html"

def get_logos(path):
    text = path.read_text(encoding="utf-8")
    m = re.search(r"const LOGOS=\{(.*?)\n\};", text, re.S)
    if not m:
        return None
    return dict(re.findall(r"(\w+):'data:image/png;base64,([^']+)'", m.group(1)))

def main():
    ref = get_logos(REFERENCE)
    new = get_logos(TARGET)
    if ref is None:
        print(f"FAIL: could not find LOGOS object in {REFERENCE}"); sys.exit(1)
    if new is None:
        print(f"FAIL: could not find LOGOS object in {TARGET}"); sys.exit(1)
    errs = []
    for k, v in ref.items():
        if k not in new:
            errs.append(f"logo '{k}' missing from {TARGET.name}")
        elif new[k] != v:
            errs.append(f"logo '{k}' corrupted: reference len {len(v)} vs current len {len(new[k])}")
    extra = set(new) - set(ref)
    if extra:
        errs.append(f"unexpected extra logo keys not in reference: {sorted(extra)}")
    if errs:
        print("LOGO INTEGRITY CHECK: FAIL")
        for e in errs:
            print(f"  - {e}")
        sys.exit(1)
    print(f"LOGO INTEGRITY CHECK: PASS ({len(ref)} logos byte-exact)")
    sys.exit(0)

if __name__ == "__main__":
    main()
