#!/usr/bin/env zsh
set -euo pipefail

cd "$(dirname "$0")"
source .venv/bin/activate
python -m uvicorn app.main:app --reload --port 8000
