#!/bin/bash
set -euo pipefail
umask 077
base="$(cd "$(dirname "$0")/.." && pwd)"
cd "$base"
test -s "$base/.runtime/n8n-chain/token" || { echo 'Clé de coordination absente.' >&2; exit 1; }
if lsof -nP -iTCP:8010 -sTCP:LISTEN >/dev/null 2>&1; then
  echo 'Le service de coordination est déjà démarré.' >&2
  exit 1
fi
exec "$base/.runtime/rag-venv/bin/python" -m uvicorn coordination.service:app --host 127.0.0.1 --port 8010
