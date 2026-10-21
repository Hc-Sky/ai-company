#!/usr/bin/env bash
set -euo pipefail
printf '%s\n' 'Vérification des services du laboratoire local.'
failed=0
for target in 'http://127.0.0.1:3100/api/health' 'http://127.0.0.1:5678/healthz' 'http://127.0.0.1:6333/healthz' 'http://127.0.0.1:6006/healthz' 'http://127.0.0.1:11434/api/tags' 'http://127.0.0.1:8008/health' 'http://127.0.0.1:8010/health' 'http://127.0.0.1:8011/health' 'http://127.0.0.1:8012/health'; do
  printf '\n%-45s ' "$target"
  if curl -fsS --max-time 4 "$target" >/dev/null; then echo 'OK'; else echo 'NON DISPONIBLE'; failed=1; fi
done
exit "$failed"
