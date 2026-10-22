#!/bin/bash
set -euo pipefail
base="$(cd "$(dirname "$0")/.." && pwd)"
cd "$base"
export PATH="/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
echo 'Démarrage du laboratoire IA'
echo 'Docker et Ollama seront ouverts si nécessaire. Cela peut prendre quelques minutes.'
if "$base/.runtime/rag-venv/bin/python" "$base/ops/gerer-laboratoire.py" start --friendly; then
  /usr/bin/open 'http://127.0.0.1:3100/LAB/inbox/mine'
  if [ -t 0 ]; then read -r -p 'Appuie sur Entrée pour fermer cette fenêtre.'; fi
else
  echo 'Le laboratoire n’est pas prêt. Le diagnostic ci-dessus indique le point à vérifier.'
  if [ -t 0 ]; then read -r -p 'Appuie sur Entrée pour fermer cette fenêtre.'; fi
  exit 1
fi
