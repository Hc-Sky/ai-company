"""Mesure du cerveau SEO sur les questions de référence : chaque question est rattachée à l'outil qui doit y répondre.

Étape 3 : on vérifie que les données et les outils couvrent chaque question (réponse exacte disponible, ou refus attendu).
La justesse des réponses rédigées par l'agent se mesurera à l'étape « Demander à Nina ».
Usage : .runtime/rag-venv/bin/python ops/evaluer-cerveau.py
"""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from coordination import cerveau, evaluation_nina, outils_seo as o

QUESTIONS = evaluation_nina.OUTIL_ATTENDU  # l'outil qui porte la bonne réponse, partagé avec l'onglet Évaluation de Nina


def refus(donnee):
    """La donnée n'existe pas dans le cerveau : la seule bonne réponse est de le dire."""
    with cerveau.connecter() as db:
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    with cerveau.connecter() as db:
        gsc = 'gsc_ligne' in tables and bool(db.execute('SELECT 1 FROM gsc_ligne LIMIT 1').fetchone())
    presente = {'Search Console': gsc, 'catalogue': 'ref_produit' in tables, 'suivi de position': False}[donnee]
    return {'refus_attendu': not presente, 'donnee': donnee}


def main():
    resultats = {}
    for q, (outil, parametres) in QUESTIONS.items():
        fonction = {'refus': refus}.get(outil) or o.OUTILS[outil][0]
        sortie = fonction(**parametres)
        if outil == 'refus':
            couvert = sortie['refus_attendu']
        elif isinstance(sortie, dict):
            couvert = 'erreur' not in sortie and any(v for v in sortie.values())
        else:
            couvert = bool(sortie)
        resultats[q] = {'outil': outil, 'couvert': couvert, 'apercu': json.dumps(sortie, ensure_ascii=False, default=str)[:160]}
    couverts = sum(r['couvert'] for r in resultats.values())
    print(json.dumps({'couverture': f'{couverts}/{len(resultats)}', 'non_couvertes': [q for q, r in resultats.items() if not r['couvert']]}, ensure_ascii=False))
    for q, r in resultats.items():
        print(q, '✓' if r['couvert'] else '✗', r['outil'], '·', r['apercu'])
    (cerveau.DOSSIER / 'evaluation.json').write_text(json.dumps(resultats, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
