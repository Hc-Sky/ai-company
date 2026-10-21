#!/bin/bash
set -euo pipefail
cd /Users/webmarketing/Documents/ai-company
export PATH="/usr/local/bin:/opt/homebrew/bin:$PATH"
if curl -fsS --max-time 2 http://127.0.0.1:3100/api/health >/dev/null 2>&1; then
  echo "Un service répond déjà sur le port 3100. Vérifiez http://127.0.0.1:3100 avant de lancer une autre instance."
  exit 0
fi
echo "Démarrage de Paperclip local. Gardez cette fenêtre ouverte. Ctrl+C pour arrêter."
exec /Users/webmarketing/Documents/ai-company/.runtime/paperclip-cli/node_modules/.bin/paperclipai run --data-dir /Users/webmarketing/Documents/ai-company/.runtime/paperclip-data --no-repair
