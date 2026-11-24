#!/usr/bin/env python3
"""Relevé de la mémoire de l'Atelier pendant un travail réel (l'agence du dimanche), pour dimensionner le serveur.

Toutes les `--intervalle` secondes pendant `--heures` : mémoire de chaque conteneur (docker stats) et de chaque processus
de l'Atelier sur l'hôte (Paperclip et son PostgreSQL, Codex, Chrome headless, portail, RAG, Ollama). Écrit un CSV, puis un
résumé : pointe de chaque composant, pointe du total (moment où la somme est la plus haute), total sans Ollama.
Lecture seule : ne lance, n'arrête ni ne modifie rien. Usage : ops/relever-memoire.py --heures 13.5
"""
import argparse
import csv
import json
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
SORTIE = RACINE / '.runtime/mesures'
# Processus de l'hôte, par motif sur la ligne de commande (premier motif qui correspond).
COMPOSANTS = [
    # Codex des agents seulement (lancé par l'Atelier avec ces options), jamais l'application ChatGPT ou Codex du Mac.
    ('codex_agents', re.compile(r'codex\S*\s+exec\s+--ignore-user-config')),
    ('chrome_headless', re.compile(r'--headless')),
    ('portail', re.compile(r'coordination\.missions')),
    ('rag', re.compile(r'rag\.service')),
    ('ollama', re.compile(r'\bollama\b', re.I)),
    ('paperclip_postgres', re.compile(r'(^|/)postgres(:|\s|$)')),  # les PostgreSQL des conteneurs ne sont pas vus de l'hôte
    ('paperclip', re.compile(r'paperclip', re.I)),
]
UNITES = {'B': 1, 'KiB': 1024, 'MiB': 1024 ** 2, 'GiB': 1024 ** 3, 'kB': 1000, 'MB': 1000 ** 2, 'GB': 1000 ** 3}


def octets(texte):
    m = re.match(r'([\d.]+)\s*([A-Za-z]+)', texte.strip())
    return float(m.group(1)) * UNITES.get(m.group(2), 1) if m else 0.0


# Docker Desktop ou Homebrew rangent `docker` hors du PATH de launchd : le chercher aussi là.
DOCKER_CHEMINS = [str(Path.home() / '.docker/bin'), '/usr/local/bin', '/opt/homebrew/bin', '/Applications/Docker.app/Contents/Resources/bin']
_dernier_signal = None


def signaler(message):
    """Écrit un incident dans le journal une seule fois tant qu'il dure (None : retour à la normale)."""
    global _dernier_signal
    if message != _dernier_signal:
        print(f'{datetime.now():%d/%m %H:%M} {message or "docker de nouveau relevé"}', file=sys.stderr, flush=True)
    _dernier_signal = message


def conteneurs():
    docker = shutil.which('docker') or shutil.which('docker', path=':'.join(DOCKER_CHEMINS))
    if not docker:
        signaler('docker introuvable : conteneurs non relevés');return {}
    try:
        r = subprocess.run([docker, 'stats', '--no-stream', '--format', '{{.Name}}\t{{.MemUsage}}'], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        signaler(f'docker stats en échec : {e}');return {}
    if r.returncode != 0:  # Docker Desktop fermé ou en démarrage : sortie vide, à signaler
        signaler(f'docker stats en échec : {r.stderr.strip()[:200] or "code " + str(r.returncode)}');return {}
    if _dernier_signal:
        signaler(None)
    mesures = {}
    for ligne in r.stdout.splitlines():
        nom, _, usage = ligne.partition('\t')
        mesures['docker:' + nom.replace('ai-company-lab-', '').removesuffix('-1')] = octets(usage.split('/')[0])
    return mesures


def processus():
    r = subprocess.run(['ps', '-axo', 'rss=,args='], capture_output=True, text=True, timeout=30)
    mesures = {nom: 0.0 for nom, _ in COMPOSANTS}
    for ligne in r.stdout.splitlines():
        rss, _, args = ligne.strip().partition(' ')
        for nom, motif in COMPOSANTS:
            if motif.search(args):
                mesures[nom] += int(rss or 0) * 1024
                break
    return mesures


def resumer(lignes, colonnes):
    mo = lambda o: round(o / 1024 ** 2)
    total = lambda l: sum(l[c] for c in colonnes)
    pic = max(lignes, key=total)
    sans_ollama = max(lignes, key=lambda l: total(l) - l.get('ollama', 0))
    return {'mesures': len(lignes), 'debut': lignes[0]['le'], 'fin': lignes[-1]['le'],
            'pointe_totale_mo': mo(total(pic)), 'pointe_totale_le': pic['le'],
            'pointe_sans_ollama_mo': mo(total(sans_ollama) - sans_ollama.get('ollama', 0)),
            'pointe_par_composant_mo': {c: mo(max(l[c] for l in lignes)) for c in colonnes},
            'a_retenir': 'Ajouter environ 1 Go pour le système (Ubuntu, Docker) sur le serveur.'}


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument('--heures', type=float, default=13.5)
    a.add_argument('--intervalle', type=int, default=60)
    o = a.parse_args()
    SORTIE.mkdir(parents=True, exist_ok=True)
    nom = datetime.now().strftime('memoire-%Y-%m-%d-%H%M')
    fichier, lignes, colonnes = SORTIE / f'{nom}.csv', [], []
    fin = time.time() + o.heures * 3600
    while time.time() < fin:
        try:
            mesure = {**conteneurs(), **processus()}
        except (OSError, subprocess.TimeoutExpired) as e:
            print(f'{datetime.now():%H:%M} relevé en échec : {e}', file=sys.stderr, flush=True)
            time.sleep(o.intervalle);continue
        colonnes = sorted(set(colonnes) | set(mesure))
        lignes.append({'le': datetime.now().isoformat(timespec='seconds'), **mesure})
        with fichier.open('w', newline='') as f:  # réécrit à chaque relevé : le fichier reste lisible si le Mac s'arrête
            w = csv.DictWriter(f, ['le'] + colonnes);w.writeheader()
            w.writerows({'le': l['le'], **{c: round(l.get(c, 0) / 1024 ** 2) for c in colonnes}} for l in lignes)
        time.sleep(o.intervalle)
    if lignes:
        for l in lignes:
            for c in colonnes:
                l.setdefault(c, 0.0)
        resume = resumer(lignes, colonnes)
        (SORTIE / f'{nom}.resume.json').write_text(json.dumps(resume, ensure_ascii=False, indent=1))
        print(json.dumps(resume, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
