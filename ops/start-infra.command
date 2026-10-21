#!/bin/bash
set -euo pipefail
base="$(cd "$(dirname "$0")/.." && pwd)"
docker=/Applications/Docker.app/Contents/Resources/bin/docker
for file in .env compose.yaml compose.n8n.lock.json compose.rag.lock.json; do
  test -f "$base/infra/$file" || { echo "Configuration absente : $file" >&2; exit 1; }
done
"$docker" info >/dev/null
"$docker" compose --env-file "$base/infra/.env" -f "$base/infra/compose.yaml" -f "$base/infra/compose.n8n.lock.json" -f "$base/infra/compose.rag.lock.json" config --quiet
"$docker" compose --env-file "$base/infra/.env" -f "$base/infra/compose.yaml" -f "$base/infra/compose.n8n.lock.json" -f "$base/infra/compose.rag.lock.json" up -d --wait --wait-timeout 180 db n8n qdrant
printf 'Infrastructure démarrée. n8n : http://127.0.0.1:5678\n'
