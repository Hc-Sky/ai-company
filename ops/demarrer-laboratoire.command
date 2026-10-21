#!/bin/bash
set -euo pipefail
base="$(cd "$(dirname "$0")/.." && pwd)"
cd "$base"
exec "$base/.runtime/rag-venv/bin/python" "$base/ops/gerer-laboratoire.py" start
