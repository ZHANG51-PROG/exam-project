#!/usr/bin/env bash
set -e

cd "$(dirname "$0")/.."

if [ ! -d ".venv" ]; then
    python -m venv .venv
fi

.venv/bin/pip install -r requirements.txt
.venv/bin/alembic upgrade head
.venv/bin/python main.py

