#!/usr/bin/env bash
set -euo pipefail
printf '%s\n' 'Vérification de connectivité : une erreur sur un composant optionnel n’est pas nécessairement un échec global.'
for target in 'http://127.0.0.1:5678/healthz' 'http://127.0.0.1:6333/healthz' 'http://127.0.0.1:8765/health'; do
  printf '\n%-45s ' "$target"
  if curl -fsS --max-time 4 "$target" >/dev/null; then echo 'OK'; else echo 'NON DISPONIBLE OU ROUTE NON PRISE EN CHARGE'; fi
done
printf '\nPour Paperclip/OpenClaw : vérifier les consoles et commandes officielles des runtimes.\n'
