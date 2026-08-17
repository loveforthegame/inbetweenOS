"""One hunt's clock, its stop switch, and what it is doing right now.

The hunt runs on a worker thread and the progress endpoint reads this from another, so
everything held here is plain values behind one lock. Nothing in here touches the
database.

Two rules this file exists to keep:

- A hunt that runs out of time keeps what it already found and says it stopped early.
  A short honest run beats a long silent one.
- What the screen shows is what the hunt actually did. Every state written here is
  written by the code that just finished the thing, never by a timer on the page.
"""
from __future__ import annotations

import threading
import time
from typing import Any

# Four minutes. Measured on a real first run: the ten aggregator searches were the whole
# four to five minutes on their own, and they now run in a pool. Ceiling: a hunt on a
# slow line still stops here and reports what it kept.
BUDGET_SECONDS = 240.0

_LOCK = threading.Lock()
_CURRENT: "Run | None" = None


class Run:
    """The live state of one hunt."""

    def __init__(self, budget: float = BUDGET_SECONDS) -> None:
        self.started = time.monotonic()
        self.budget = float(budget)
        self.cancelled = False
        self.finished = False
        self.stopped_reason: str | None = None
        self.sources: dict[str, dict[str, Any]] = {}
        self.phase = "starting"

    # ---------------------------------------------------------------- the clock
    def elapsed(self) -> float:
        return time.monotonic() - self.started

    def left(self) -> float:
        return max(0.0, self.budget - self.elapsed())

    def stop_reason(self) -> str | None:
        """Why the hunt should stop now, or None to carry on.

        Called at every checkpoint. The reason is kept so the run can say which of the
        two happened rather than just ending.
        """
        if self.cancelled:
            self.stopped_reason = "you stopped it"
            return self.stopped_reason
        if self.left() <= 0:
            self.stopped_reason = f"it hit the {int(self.budget // 60)} minute limit"
            return self.stopped_reason
        return None

    def stopped(self) -> bool:
        return self.stop_reason() is not None

    def cancel(self) -> None:
        self.cancelled = True

    # ---------------------------------------------------------------- what it is doing
    def source(self, key: str, state: str, **fields: Any) -> None:
        with _LOCK:
            row = self.sources.setdefault(key, {"key": key})
            row["state"] = state
            row.update(fields)

    def snapshot(self) -> dict[str, Any]:
        with _LOCK:
            sources = [dict(v) for v in self.sources.values()]
        return {
            "running": not self.finished,
            "elapsed": round(self.elapsed(), 1),
            "budget": self.budget,
            "phase": self.phase,
            "cancelled": self.cancelled,
            "stopped_reason": self.stopped_reason,
            "sources": sources,
        }


def start(budget: float = BUDGET_SECONDS) -> Run:
    global _CURRENT
    run = Run(budget)
    _CURRENT = run
    return run


def current() -> Run | None:
    return _CURRENT


def cancel_current() -> bool:
    """True if there was a hunt to stop. The hunt stops at its next checkpoint, keeps
    what it has already found, and stores it."""
    run = _CURRENT
    if run is None or run.finished:
        return False
    run.cancel()
    return True
