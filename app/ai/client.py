"""The one place Claude is called.

Two backends behind one seam, detected at runtime (BUILD_PLAN section 3b):

    claude CLI on PATH and authenticated  ->  subprocess, --output-format json
    ANTHROPIC_API_KEY set                 ->  Anthropic SDK
    neither                               ->  onboarding explains both paths

Hard rule 8 lives here as a code path, not a convention: `model_for()` returns the
artifact model for anything that becomes an artifact with the user's name on it, and
`assert_not_cheap()` refuses to run those on a small model even if someone
reconfigures one.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from typing import Any, Literal

from app.config import get_settings

Backend = Literal["sdk", "cli", "none"]

BACKEND_LABELS: dict[str, str] = {
    "sdk": "Anthropic API key",
    "cli": "Claude Code CLI",
    "none": "not connected",
}

BACKEND_HELP: dict[str, str] = {
    "sdk": "Using your ANTHROPIC_API_KEY. Nothing but the words we write for you is sent.",
    "cli": "Using the Claude CLI you are already signed in to. No API key needed.",
    "none": (
        "Pick one: sign in to the Claude CLI (free with Claude Pro or Max), "
        "or set ANTHROPIC_API_KEY. Everything else works without it."
    ),
}

# Anything that becomes an artifact with the user's name on it, or any accept/reject
# judged against the user's own criteria. These always run on the artifact model.
ARTIFACT_TASKS = frozenset(
    {
        "generate_cv",
        "steer_bullet",
        "opener",
        "coach",
        "readback",
        "ats_assess",
        "criteria_decide",
    }
)

# Model names that must never carry the user's name. Checked by a test, not trusted.
CHEAP_MODELS = ("haiku", "instant", "mini", "nano", "flash", "small", "lite")


class LLMUnavailable(RuntimeError):
    """No backend. The caller degrades honestly rather than inventing output."""


def detect_backend() -> Backend:
    if os.environ.get("JOBSEEKER_FORCE_BACKEND") in ("sdk", "cli", "none"):
        return os.environ["JOBSEEKER_FORCE_BACKEND"]  # type: ignore[return-value]
    if os.environ.get("ANTHROPIC_API_KEY"):
        return "sdk"
    if shutil.which("claude"):
        return "cli"
    return "none"


def model_for(task: str) -> str:
    s = get_settings()
    return s.model_artifact if task in ARTIFACT_TASKS else s.model_base


def assert_not_cheap(task: str, model: str) -> None:
    """Hard rule 8. A misconfigured settings file must fail loudly, not quietly ship a
    resume written by a small model."""
    if task in ARTIFACT_TASKS and any(c in model.lower() for c in CHEAP_MODELS):
        raise ValueError(
            f"'{task}' carries your name and may not run on {model}. "
            "Set JOBSEEKER_MODEL_ARTIFACT to a full-size model."
        )


def _balanced_spans(text: str, opener: str, closer: str) -> list[tuple[int, int]]:
    """Every balanced (start, end) pair, ignoring braces inside strings."""
    spans: list[tuple[int, int]] = []
    stack: list[int] = []
    in_string = False
    escaped = False
    for i, ch in enumerate(text):
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch == opener:
            stack.append(i)
        elif ch == closer and stack:
            start = stack.pop()
            spans.append((start, i + 1))
    return spans


def _extract_json(text: str) -> Any:
    """Models wrap JSON in prose or a fence. Take the LARGEST value that parses.

    Taking the FIRST one meant a reply that opened with a sentence containing a stray
    brace parsed into an empty object, and the caller got zero bullets with no error at
    all. Largest-wins finds the real payload wherever it sits.
    """
    t = (text or "").strip()
    if not t:
        raise LLMUnavailable("The model returned nothing.")
    candidates: list[str] = []
    for fence in re.findall(r"```(?:json)?\s*(.+?)```", t, re.S):
        candidates.append(fence.strip())
    candidates.append(t)
    for source in candidates:
        try:
            return json.loads(source)
        except json.JSONDecodeError:
            pass
    best: Any = None
    best_len = 0
    for opener, closer in (("{", "}"), ("[", "]")):
        for start, end in _balanced_spans(t, opener, closer):
            if end - start <= best_len:
                continue
            try:
                value = json.loads(t[start:end])
            except json.JSONDecodeError:
                continue
            best, best_len = value, end - start
    if best is None:
        raise LLMUnavailable("The model did not return usable JSON.")
    return best


def _is_empty(value: Any) -> bool:
    return value is None or (isinstance(value, (dict, list, str)) and len(value) == 0)


def _call_sdk(model: str, system: str, prompt: str, max_tokens: int) -> str:
    try:
        import anthropic  # type: ignore
    except Exception as exc:  # pragma: no cover - import guard
        raise LLMUnavailable(f"The anthropic package is not installed. ({exc})")
    client = anthropic.Anthropic()
    try:
        msg = client.messages.create(
            model=model,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": prompt}],
        )
    except Exception as exc:
        raise LLMUnavailable(f"Claude could not be reached. ({exc})")
    return "".join(getattr(b, "text", "") for b in msg.content)


def _call_cli(model: str, system: str, prompt: str, timeout: int) -> str:
    exe = shutil.which("claude")
    if not exe:
        raise LLMUnavailable("The claude CLI is not on your PATH.")
    cmd = [exe, "-p", "--output-format", "json", "--model", model]
    if system:
        cmd += ["--append-system-prompt", system]
    try:
        proc = subprocess.run(
            cmd, input=prompt, capture_output=True, text=True, timeout=timeout, encoding="utf-8"
        )
    except subprocess.TimeoutExpired:
        raise LLMUnavailable("The Claude CLI took too long and was stopped.")
    except OSError as exc:
        raise LLMUnavailable(f"The Claude CLI could not be started. ({exc})")
    if proc.returncode != 0:
        raise LLMUnavailable((proc.stderr or "The Claude CLI returned an error.").strip()[:400])
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return proc.stdout
    if isinstance(payload, dict):
        return payload.get("result") or payload.get("text") or proc.stdout
    return proc.stdout


def complete(
    task: str,
    prompt: str,
    *,
    system: str = "",
    max_tokens: int = 2000,
    timeout: int = 180,
    model: str | None = None,
) -> tuple[str, str]:
    """Returns (text, model_used). Raises LLMUnavailable and never fabricates."""
    chosen = model or model_for(task)
    assert_not_cheap(task, chosen)
    backend = detect_backend()
    if backend == "sdk":
        return _call_sdk(chosen, system, prompt, max_tokens), chosen
    if backend == "cli":
        return _call_cli(chosen, system, prompt, timeout), chosen
    raise LLMUnavailable(BACKEND_HELP["none"])


GUARD = "Reply with JSON only. No prose before it, no prose after it, no code fence."

# The CLI path runs inside another assistant's system prompt, which outranks an
# appended instruction: asked for JSON in the system message alone, it answered in
# markdown and the caller got a 503. The guard therefore goes in the USER message too,
# where it is the last thing read, and a single blunt retry follows a miss.
RETRY_GUARD = (
    "Your previous reply was not valid JSON. Output the JSON object and nothing else. "
    "Do not explain. Do not apologise. Do not wrap it in a code fence. "
    "The first character of your reply must be { or [."
)


def complete_json(task: str, prompt: str, *, system: str = "", max_tokens: int = 2000) -> tuple[Any, str]:
    full_system = (system + "\n\n" + GUARD).strip()
    text, used = complete(task, prompt + "\n\n" + GUARD, system=full_system, max_tokens=max_tokens)
    try:
        value = _extract_json(text)
        # An empty object is what a stray brace in a sentence of prose parses into. It
        # is a miss, not an answer, so it retries rather than returning nothing.
        if not _is_empty(value):
            return value, used
    except LLMUnavailable:
        pass
    text, used = complete(
        task,
        prompt + "\n\n" + RETRY_GUARD,
        system=full_system,
        max_tokens=max_tokens,
        model=used,
    )
    return _extract_json(text), used
