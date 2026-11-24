#!/usr/bin/env python3
"""Sauvegarde automatique de l'Atelier : tous les deux jours, copie hors de la machine, rotation.

Lancé chaque heure par launchd (Mac) ou cron (serveur) ; ne fait quelque chose que si la dernière sauvegarde a plus de
`--tous-les` heures et que rien ne travaille (étape de l'agence, mission en cours, maintenance déjà posée). Il lance alors
`./atelier backup` (capture chiffrée + restauration de contrôle, voir docs/SAUVEGARDE_RESTAURATION.md), copie le paquet
dans `--copie` (iCloud Drive sur le Mac), puis garde, ici et là-bas, les 3 derniers paquets et le dernier de chacun des
3 derniers mois. La clé (.runtime/backup-master.key) n'est jamais copiée. En cas d'échec : notification macOS et journal.
Usage : ops/sauvegarde-auto.py [--copie DOSSIER] [--tous-les 44] [--forcer] [--essai]
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))
LOCAL = RACINE / 'backups'
ICLOUD = Path.home() / 'Library/Mobile Documents/com~apple~CloudDocs/Atelier - sauvegardes'
NOM = re.compile(r'^lab-(\d{8}T\d{6}Z)-')
GARDER_DERNIERS, GARDER_MOIS = 3, 3


def dire(message):
    print(f'{datetime.now():%d/%m %H:%M} {message}', flush=True)


def prevenir(message):
    dire(message)
    if sys.platform == 'darwin':
        subprocess.run(['osascript', '-e', f'display notification {json.dumps(message)} with title "Atelier : sauvegarde"'], capture_output=True)


def date_paquet(dossier):
    m = NOM.match(dossier.name)
    return datetime.strptime(m.group(1), '%Y%m%dT%H%M%SZ').replace(tzinfo=timezone.utc) if m and (dossier / 'snapshot.tar.enc').is_file() else None


def paquets(base):
    return sorted(((d, date_paquet(d)) for d in base.iterdir() if date_paquet(d)), key=lambda x: x[1], reverse=True) if base.is_dir() else []


def a_garder(liste):
    """Les 3 plus récents, plus le plus récent de chacun des 3 derniers mois représentés."""
    garder = {d for d, _ in liste[:GARDER_DERNIERS]}
    mois = []
    for d, le in liste:
        cle = (le.year, le.month)
        if cle not in mois:
            mois.append(cle)
            if len(mois) <= GARDER_MOIS:
                garder.add(d)
    return garder


def tourner(base, essai):
    liste = paquets(base)
    garder = a_garder(liste)
    for d, _ in liste:
        if d not in garder:
            dire(('(essai) ' if essai else '') + f'retiré : {base.name}/{d.name}')
            if not essai:
                shutil.rmtree(d)


def occupe():
    """Raison de ne pas sauvegarder maintenant, ou None."""
    if (RACINE / '.runtime/maintenance.json').exists():
        return 'maintenance déjà posée (à examiner)'
    for p in (RACINE / '.runtime/missions/jobs').glob('*.json'):
        if json.loads(p.read_text()).get('status') in {'FRAMING', 'EXECUTING'}:
            return 'mission en cours'
    from coordination import agence_seo
    if agence_seo.vue().get('en_cours'):
        return "étape de l'agence en cours"
    return None


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument('--copie', type=Path, default=ICLOUD, help='Dossier hors de la machine (par défaut : iCloud Drive).')
    a.add_argument('--tous-les', type=float, default=44, help="Heures minimales depuis la dernière sauvegarde (44 : tous les deux jours, avec de la marge).")
    a.add_argument('--forcer', action='store_true', help="Sauvegarder même si la dernière est récente.")
    a.add_argument('--essai', action='store_true', help='Montrer ce qui serait fait, sans rien lancer ni retirer.')
    o = a.parse_args()
    derniers = paquets(LOCAL)
    if derniers and not o.forcer and datetime.now(timezone.utc) - derniers[0][1] < timedelta(hours=o.tous_les):
        return
    raison = occupe()
    if raison:
        dire(f'sauvegarde reportée : {raison}');return
    if o.essai:
        dire('(essai) ./atelier backup, puis copie et rotation')
    else:
        dire('sauvegarde : début')
        fin = subprocess.run([str(RACINE / 'atelier'), 'backup'], cwd=RACINE, capture_output=True, text=True)
        if fin.returncode != 0:
            prevenir(f'échec de la sauvegarde (code {fin.returncode}) : voir .runtime/lifecycle/sauvegarde-auto.log')
            print((fin.stdout + fin.stderr)[-3000:], flush=True);sys.exit(1)
    nouveau = paquets(LOCAL)[0][0] if paquets(LOCAL) else None
    if nouveau and not o.essai:
        try:
            cible = o.copie / nouveau.name
            cible.mkdir(parents=True, exist_ok=True)
            shutil.copy2(nouveau / 'snapshot.tar.enc', cible / 'snapshot.tar.enc.partiel')
            (cible / 'snapshot.tar.enc.partiel').replace(cible / 'snapshot.tar.enc')  # jamais de paquet tronqué sous le vrai nom
            dire(f'copié hors de la machine : {cible}')
        except OSError as e:
            prevenir(f'sauvegarde faite, mais copie hors de la machine impossible : {e}');sys.exit(1)
    tourner(LOCAL, o.essai)
    tourner(o.copie, o.essai)
    if not o.essai:
        dire('sauvegarde : terminée')


if __name__ == '__main__':
    main()
