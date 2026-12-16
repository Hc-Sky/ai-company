#!/usr/bin/env python3
"""Passage des images des articles de l'ERP (coordination/images_erp.py), lancé par launchd toutes les 10 minutes.

    .runtime/rag-venv/bin/python ops/images-erp.py              un passage maintenant
    .runtime/rag-venv/bin/python ops/images-erp.py --installer  tâche launchd fr.atelier.images-erp (toutes les 10 min)
    .runtime/rag-venv/bin/python ops/images-erp.py --retirer    arrête et retire la tâche

Sans `.env.images` complet, un passage lit seulement l'ERP (lecture seule) et ne génère rien. Sur un serveur Linux,
remplacer launchd par un minuteur systemd ou cron qui lance la première commande.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
ETIQUETTE = 'fr.atelier.images-erp'
PLIST = Path.home() / 'Library/LaunchAgents' / f'{ETIQUETTE}.plist'
JOURNAL = ROOT / '.runtime/images-erp/passages.log'


def plist(python, intervalle=600):
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>{ETIQUETTE}</string>
  <key>ProgramArguments</key>
  <array><string>{python}</string><string>{ROOT / 'ops/images-erp.py'}</string></array>
  <key>WorkingDirectory</key><string>{ROOT}</string>
  <key>StartInterval</key><integer>{intervalle}</integer>
  <key>RunAtLoad</key><true/>
  <key>StandardOutPath</key><string>{JOURNAL}</string>
  <key>StandardErrorPath</key><string>{JOURNAL}</string>
</dict>
</plist>
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--installer', action='store_true')
    parser.add_argument('--retirer', action='store_true')
    args = parser.parse_args()
    domaine = f'gui/{os.getuid()}'
    if args.installer or args.retirer:
        subprocess.run(['launchctl', 'bootout', domaine, str(PLIST)], capture_output=True)
        if args.retirer:
            PLIST.unlink(missing_ok=True)
            print('Tâche retirée.')
            return
        JOURNAL.parent.mkdir(parents=True, exist_ok=True)
        PLIST.write_text(plist(sys.executable))
        subprocess.run(['launchctl', 'bootstrap', domaine, str(PLIST)], check=True)
        print(f'Tâche {ETIQUETTE} installée : un passage toutes les 10 minutes.')
        return
    from coordination import images_erp
    print(json.dumps(images_erp.passage(), ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
