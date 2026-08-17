#!/usr/bin/env bash
# inbetween_. One command, a browser opens, everything stays on this machine.
set -euo pipefail
cd "$(dirname "$0")"

if command -v uv >/dev/null 2>&1; then
  # aggregators is included on purpose. Without it Naukri, Indeed, Glassdoor and
  # LinkedIn are all off, and a fresh clone quietly ships with four boards dark. It stays
  # optional in pyproject, because the tests and CI are built to pass without it.
  exec uv run --extra dev --extra aggregators python -m app
fi

if [ ! -d ".venv" ]; then
  echo "Setting up a virtual environment. This happens once."
  python3 -m venv .venv
  ./.venv/bin/pip install --quiet --upgrade pip
  ./.venv/bin/pip install --quiet -e ".[dev,aggregators]"
fi
exec ./.venv/bin/python -m app
