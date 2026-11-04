"""Mesure du cerveau SEO sur les questions de référence : chaque question est rattachée à l'outil qui doit y répondre.

Étape 3 : on vérifie que les données et les outils couvrent chaque question (réponse exacte disponible, ou refus attendu).
La justesse des réponses rédigées par l'agent se mesurera à l'étape « Demander à Nina ».
Usage : .runtime/rag-venv/bin/python ops/evaluer-cerveau.py
"""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from coordination import cerveau, outils_seo as o

QUESTIONS = {
    'A1': ('plan_page', {'route': '/'}), 'A2': ('pages', {'type_page': 'pillar'}), 'A3': ('plan_page', {'route': '/plateaux-aperitifs/'}),
    'A4': ('silos', {}), 'A5': ('pages', {'silo': 'yachting'}), 'A6': ('plan_page', {'route': '/traiteur-haut-de-gamme/'}), 'A7': ('pages', {'porte': 'Support'}),
    'B1': ('plan_page', {'route': '/plateaux-aperitifs/planches-apero/'}), 'B2': ('mot_cle', {'texte': 'traiteur buffet anniversaire'}),
    'B3': ('mots_cles_sans_page', {'limite': 10}), 'B4': ('cannibalisation', {}), 'B5': ('mot_cle', {'texte': 'plateau de fromage'}),
    'B6': ('mots_cles_sans_page', {'volume_min': 500, 'kd_max': 20, 'intention': 'Transactional', 'pertinence': None}), 'B7': ('regles_haut_de_gamme', {}),
    'B8': ('trouver_page', {'texte': 'planche apero'}), 'C1': ('regles', {}), 'C2': ('plan_page', {'route': '/traiteur-nice/'}), 'C3': ('orphelines', {}),
    'C4': ('profondeur', {}), 'C5': ('liens_hors_silo', {}), 'C6': ('ancres_vers', {'route': '/plateaux-aperitifs/'}),
    'D1': ('concurrent_sans_page', {'domaine': 'toutetbon.fr'}), 'D2': ('pages_concurrentes', {'domaine': 'firmin-traiteur.com'}), 'D3': ('concurrents', {}),
    'D4': ('concurrent_sans_page', {'volume_min': 100}), 'E1': ('audit_site', {}), 'E2': ('audit_site', {}), 'E3': ('redirections_a_prevoir', {}),
    'F1': ('trouver_page', {'texte': 'apéro dînatoire'}), 'F2': ('plan_page', {'route': '/plateaux-aperitifs/plateaux-fromage/'}), 'F3': ('plan_page', {'route': '/plateaux-aperitifs/plateau-aperitif-festif/'}),
    'G1': ('refus', {'donnee': 'Search Console'}), 'G2': ('refus', {'donnee': 'catalogue'}), 'G3': ('refus', {'donnee': 'suivi de position'}),
}


def regles_haut_de_gamme():
    with cerveau.connecter() as db:
        return [dict(r) for r in db.execute("SELECT texte, volume, kd, detail FROM ref_mesure WHERE detail LIKE 'décision :%'")]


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
        fonction = {'regles_haut_de_gamme': regles_haut_de_gamme, 'refus': refus}.get(outil) or o.OUTILS[outil][0]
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
