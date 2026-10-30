#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
exec .runtime/rag-venv/bin/python -m uvicorn coordination.missions:app --host 127.0.0.1 --port 8012
