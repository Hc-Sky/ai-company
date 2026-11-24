#!/usr/bin/env bash
# Suite locale complète : tests Python et Node, sans service, modèle ni mission.
set -uo pipefail
shopt -s nullglob
cd "$(dirname "$0")/.."
failed=0
export ATELIER_TRAVAIL_FORCE="$(mktemp -d)/travailler-maintenant.json"  # jamais le vrai réglage de l'agence
.runtime/rag-venv/bin/python -m unittest discover -s tests -p 'test_*.py' || failed=1
for file in tests/*.test.cjs tests/*.test.mjs; do
  node --test "$file" || failed=1
done
if [[ $failed -eq 0 ]]; then echo 'Suite complète : OK'; else echo 'Suite complète : ÉCHEC' >&2; fi
exit "$failed"
