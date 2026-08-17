#!/usr/bin/env python3
"""Static checks over the ES module graph in web/js/.

There is no build step, which is the point, but it also means nothing catches a typo
in an import until a user clicks the screen that needs it. These three checks are the
build step's useful half, without the toolchain:

  1. every import path resolves to a file that exists
  2. every named import is actually exported by that file
  3. every module parses (via `node --check`, when node is present)

Written because a missing export in a vanilla ES module fails silently at runtime with
a blank screen, which is exactly the failure mode this product must not have.
"""
from __future__ import annotations

import json
import pathlib
import re
import subprocess
import shutil
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
JS_DIR = ROOT / "web" / "js"

IMPORT_RX = re.compile(
    r"""^\s*import\s+(?P<clause>[^'";]*?)\s*from\s*['"](?P<path>[^'"]+)['"]""",
    re.M,
)
SIDE_EFFECT_RX = re.compile(r"""^\s*import\s*['"](?P<path>[^'"]+)['"]""", re.M)
DYNAMIC_RX = re.compile(r"""import\(\s*['"](?P<path>[^'"]+)['"]\s*\)""")
EXPORT_NAMED = re.compile(
    r"^\s*export\s+(?:async\s+)?(?:const|let|var|function|class)\s+([A-Za-z_$][\w$]*)", re.M
)
EXPORT_LIST = re.compile(r"^\s*export\s*\{([^}]*)\}", re.M)
EXPORT_DEFAULT = re.compile(r"^\s*export\s+default\b", re.M)


def modules() -> list[pathlib.Path]:
    return sorted(JS_DIR.rglob("*.js"))


def exports_of(path: pathlib.Path) -> set[str]:
    text = path.read_text(encoding="utf-8")
    names = set(EXPORT_NAMED.findall(text))
    for block in EXPORT_LIST.findall(text):
        for part in block.split(","):
            part = part.strip()
            if not part:
                continue
            names.add(part.split(" as ")[-1].strip())
    if EXPORT_DEFAULT.search(text):
        names.add("default")
    return names


def named_imports(clause: str) -> list[str]:
    """'{ a, b as c }' and 'x, { y }' both reduce to the names actually required."""
    out = []
    braces = re.search(r"\{([^}]*)\}", clause)
    if braces:
        for part in braces.group(1).split(","):
            part = part.strip()
            if part:
                out.append(part.split(" as ")[0].strip())
    default_part = clause.split("{")[0].strip().rstrip(",").strip()
    if default_part and not default_part.startswith("*"):
        out.append("default")
    return out


def check_graph() -> list[str]:
    errs: list[str] = []
    for path in modules():
        text = path.read_text(encoding="utf-8")
        specs = [(m.group("path"), m.group("clause")) for m in IMPORT_RX.finditer(text)]
        specs += [(m.group("path"), "") for m in SIDE_EFFECT_RX.finditer(text)]
        specs += [(m.group("path"), "") for m in DYNAMIC_RX.finditer(text)]
        for spec, clause in specs:
            if not spec.startswith("."):
                errs.append(f"{path.relative_to(ROOT)} imports '{spec}', which needs a bundler")
                continue
            target = (path.parent / spec).resolve()
            if not target.exists():
                errs.append(f"{path.relative_to(ROOT)} imports '{spec}', which does not exist")
                continue
            have = exports_of(target)
            for name in named_imports(clause):
                if name == "default":
                    continue
                if name not in have:
                    errs.append(
                        f"{path.relative_to(ROOT)} imports {{{name}}} from '{spec}', "
                        f"which does not export it"
                    )
    return errs


def check_parses() -> list[str]:
    node = shutil.which("node")
    if not node:
        return []  # not a failure: node is not a requirement of this app
    errs = []
    with tempfile.TemporaryDirectory() as tmp:
        tmpdir = pathlib.Path(tmp)
        for path in modules():
            copy = tmpdir / (path.stem + ".mjs")
            copy.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
            proc = subprocess.run([node, "--check", str(copy)], capture_output=True, text=True)
            if proc.returncode != 0:
                first = (proc.stderr or "").strip().splitlines()
                errs.append(f"{path.relative_to(ROOT)} does not parse: {first[-1] if first else ''}")
    return errs


def check_dataset_keys() -> list[str]:
    """`data-open-job` reads back as `dataset.openJob`. Getting that casing wrong is a
    silent undefined, which is a dead button rather than an error."""
    errs = []
    for path in modules():
        text = path.read_text(encoding="utf-8")
        attrs = set(re.findall(r'data-([a-z0-9-]+)=', text))
        reads = set(re.findall(r"\.dataset\.([A-Za-z0-9_]+)", text))
        expected = {a: re.sub(r"-(\w)", lambda m: m.group(1).upper(), a) for a in attrs}
        for attr, camel in expected.items():
            if "-" in attr and attr in reads:
                errs.append(
                    f"{path.relative_to(ROOT)} reads .dataset.{attr}; "
                    f"the browser exposes data-{attr} as .dataset.{camel}"
                )
    return errs


CHECKS = [
    ("every import resolves", check_graph),
    ("every module parses", check_parses),
    ("dataset keys are camelCase", check_dataset_keys),
]


def run() -> list[str]:
    errs: list[str] = []
    for _, fn in CHECKS:
        errs += fn()
    return errs


def main() -> int:
    errs = run()
    if errs:
        print("JS MODULE CHECK: FAIL")
        for e in errs:
            print(f"  - {e}")
        return 1
    print(f"JS MODULE CHECK: PASS ({len(modules())} modules)")
    for name, _ in CHECKS:
        print(f"  ok  {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
