"""The build guards and the guard proof, wired into the suite so CI runs both.

`checks/build_guards.py` says the shipped frontend is intact.
`checks/prove_guards.py` says the guards themselves still work, by breaking each one
once and putting the file back.
"""
from __future__ import annotations

from checks import build_guards, logo_integrity, prove_guards


def test_build_guards_pass():
    assert build_guards.run() == []


def test_logos_survived_the_split_out_of_the_demo():
    assert logo_integrity.run() == []


def test_every_guard_actually_fails_when_broken():
    """Proven, not trusted. Each mutation is reverted in a finally block, and the
    prover verifies the restore by hash before returning."""
    for name, path, find, replace, guard in prove_guards.MUTATIONS:
        passed, detail = prove_guards.prove(name, path, find, replace, guard)
        assert passed, f"{name}: {detail}"
    assert build_guards.run() == [], "the tree was not restored after the proof"
