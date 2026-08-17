# Job Seeker OS. One command, a browser opens, everything stays on this machine.
$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

if (Get-Command uv -ErrorAction SilentlyContinue) {
  uv run --extra dev python -m app
  exit $LASTEXITCODE
}

if (-not (Test-Path ".venv")) {
  Write-Host "Setting up a virtual environment. This happens once."
  python -m venv .venv
  & .venv\Scripts\python.exe -m pip install --quiet --upgrade pip
  & .venv\Scripts\python.exe -m pip install --quiet -e ".[dev]"
}
& .venv\Scripts\python.exe -m app
