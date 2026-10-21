#!/bin/zsh
set -eu
cd "$(dirname "$0")/.."
exec .runtime/rag-venv/bin/python -m uvicorn coordination.benchmark:app --host 127.0.0.1 --port 8011
