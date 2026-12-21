#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
if [ ! -d ".venv" ]; then
  python3 -m venv .venv
fi
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
echo "Starting EchoLab Full Clone at http://localhost:8000"
uvicorn app:app --host 127.0.0.1 --port 8000