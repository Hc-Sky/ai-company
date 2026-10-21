#!/bin/bash
set -euo pipefail
umask 077
base="$(cd "$(dirname "$0")/.." && pwd)"
cd "$base"
runner="$base/.runtime/rag-venv/bin/python"
test -x "$runner" || { echo 'Environnement documentaire absent : reprendre installation RAG.' >&2; exit 1; }
test -s "$base/.runtime/rag-token" || { echo 'Clé documentaire absente.' >&2; exit 1; }
if lsof -nP -iTCP:8008 -sTCP:LISTEN >/dev/null 2>&1; then
  echo 'Le port 8008 est déjà occupé. Vérifier le service avant un second démarrage.' >&2
  exit 1
fi
export OLLAMA_HOST=http://127.0.0.1:11434
export QDRANT_URL=http://127.0.0.1:6333
export EMBED_MODEL=nomic-embed-text
export RAG_COLLECTION=demo_company_public
export PYTHONPYCACHEPREFIX="$base/.runtime/pycache"
curl --max-time 3 -fsS "$OLLAMA_HOST/api/tags" >/dev/null || { echo 'Ouvrir Ollama avant de démarrer la recherche.' >&2; exit 1; }
curl --max-time 3 -fsS "$QDRANT_URL/readyz" >/dev/null || { echo 'Démarrer Qdrant avant la recherche.' >&2; exit 1; }
export RAG_TOKEN="$(cat "$base/.runtime/rag-token")"
echo 'Recherche locale : http://127.0.0.1:8008/health — Ctrl+C pour arrêter.'
exec "$runner" -m uvicorn rag.service:app --host 127.0.0.1 --port 8008
