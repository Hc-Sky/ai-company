#!/bin/bash
set -euo pipefail
base="$(cd "$(dirname "$0")/.." && pwd)"
docker="$(command -v docker || echo /Applications/Docker.app/Contents/Resources/bin/docker)"
files=(compose.yaml compose.n8n.lock.json compose.rag.lock.json compose.phoenix.yaml)
services=(db n8n qdrant phoenix)
if [[ "$(uname -s)" != "Darwin" ]]; then
  files+=(compose.linux.yaml)
  services+=(ollama relais-hote)
fi
args=()
for file in .env "${files[@]}"; do
  test -f "$base/infra/$file" || { echo "Configuration absente : $file" >&2; exit 1; }
  [[ "$file" == .env ]] || args+=(-f "$base/infra/$file")
done
"$docker" info >/dev/null
"$docker" compose --env-file "$base/infra/.env" "${args[@]}" config --quiet
"$docker" compose --env-file "$base/infra/.env" "${args[@]}" pull -q "${services[@]}"
"$docker" compose --env-file "$base/infra/.env" "${args[@]}" up -d --wait --wait-timeout 300 "${services[@]}"
printf 'Infrastructure démarrée. n8n : http://127.0.0.1:5678 ; Phoenix : http://127.0.0.1:6006\n'
