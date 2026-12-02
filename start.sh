#!/usr/bin/env bash
# LeadDesk launcher for macOS / Linux
cd "$(dirname "$0")"
PY=python3
command -v $PY >/dev/null 2>&1 || { echo "Python 3.11+ is required: https://www.python.org/downloads/"; exit 1; }
if [ ! -x ".venv/bin/python" ]; then
  echo "First run: setting things up, this takes 2-3 minutes..."
  $PY -m venv .venv || exit 1
  .venv/bin/python -m pip install --upgrade pip >/dev/null
fi
# install / update packages whenever requirements.txt changes
if ! cmp -s requirements.txt .venv/req_installed.txt; then
  echo "Installing packages..."
  .venv/bin/python -m pip install -r requirements.txt || { echo "Installing packages failed."; exit 1; }
  cp requirements.txt .venv/req_installed.txt
fi
exec .venv/bin/python app.py
