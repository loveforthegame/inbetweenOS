#!/usr/bin/env bash
# Job Seeker OS. One command, a browser opens, everything stays on this machine.
set -euo pipefail
cd "$(dirname "$0")"

if command -v uv >/dev/null 2>&1; then
  exec uv run --extra dev python -m app
fi

if [ ! -d ".venv" ]; then
  echo "Setting up a virtual environment. This happens once."
  python3 -m venv .venv
  ./.venv/bin/pip install --quiet --upgrade pip
  ./.venv/bin/pip install --quiet -e ".[dev]"
fi
exec ./.venv/bin/python -m app
