@echo off
REM inbetween_. One command, a browser opens, everything stays on this machine.
cd /d "%~dp0"

where uv >nul 2>nul
if %errorlevel%==0 (
  uv run --extra dev --extra aggregators python -m app
  goto :eof
)

if not exist ".venv" (
  echo Setting up a virtual environment. This happens once.
  python -m venv .venv
  .venv\Scripts\python.exe -m pip install --quiet --upgrade pip
  .venv\Scripts\python.exe -m pip install --quiet -e ".[dev,aggregators]"
)
.venv\Scripts\python.exe -m app
