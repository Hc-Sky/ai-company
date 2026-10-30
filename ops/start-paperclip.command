#!/bin/bash
set -euo pipefail
base="$(cd "$(dirname "$0")/.." && pwd)"
cd "$base"
export PATH="$base/.runtime/node/bin:/usr/local/bin:/opt/homebrew/bin:$PATH"
if curl -fsS --max-time 2 http://127.0.0.1:3100/api/health >/dev/null 2>&1; then
  echo "Un service répond déjà sur le port 3100. Vérifiez http://127.0.0.1:3100 avant de lancer une autre instance."
  exit 0
fi
echo "Démarrage de Paperclip local. Gardez cette fenêtre ouverte. Ctrl+C pour arrêter."
paperclip="$base/.runtime/paperclip-cli/node_modules/.bin/paperclipai"
# Première exécution sur cette machine : configuration locale par défaut, accès limité à la boucle locale.
if [[ ! -f "$base/.runtime/paperclip-data/instances/default/config.json" ]]; then
  exec "$paperclip" onboard --yes --data-dir "$base/.runtime/paperclip-data"
fi
exec "$paperclip" run --data-dir "$base/.runtime/paperclip-data" --no-repair
