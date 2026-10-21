#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../infra"
if [[ -e .env ]]; then echo 'infra/.env existe déjà ; aucune modification.'; exit 0; fi
cp .env.example .env
python3 - <<'PY'
from pathlib import Path
import secrets
p=Path('.env')
s=p.read_text(encoding='utf-8')
s=s.replace('REMPLACER_PAR_SECRET_LONG',secrets.token_urlsafe(48))
s=s.replace('REMPLACER_PAR_CLE_DE_32_CARACTERES_MINIMUM',secrets.token_urlsafe(48))
p.write_text(s,encoding='utf-8')
p.chmod(0o600)
PY
printf '%s\n' 'infra/.env créé avec secrets aléatoires ; vérifier les images et les valeurs AVANT docker compose up.'
