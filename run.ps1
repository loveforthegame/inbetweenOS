# inbetween_. One command, a browser opens, everything stays on this machine.
$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

if (Get-Command uv -ErrorAction SilentlyContinue) {
  # aggregators is included on purpose. Without it Naukri, Indeed, Glassdoor and
  # LinkedIn are all off, and a fresh clone quietly ships with four boards dark. It stays
  # optional in pyproject, because the tests and CI are built to pass without it.
  uv run --extra dev --extra aggregators python -m app
  exit $LASTEXITCODE
}

if (-not (Test-Path ".venv")) {
  Write-Host "Setting up a virtual environment. This happens once."
  python -m venv .venv
  & .venv\Scripts\python.exe -m pip install --quiet --upgrade pip
  & .venv\Scripts\python.exe -m pip install --quiet -e ".[dev,aggregators]"
}
& .venv\Scripts\python.exe -m app
