"""Phase 4 : justesse des réponses de Nina sur les questions de référence (`.runtime/lbt/questions_reference.md`).

  controle             sans modèle : outils choisis, outil attendu présent, taille du dossier ; aucun token.
  repondre [IDS] [--refaire]  appels Codex réels (abonnement), une question après l'autre, reprise possible ;
                       --plafond N arrête la série dès que N tokens cumulés sont atteints (défaut 400 000).
  noter ID VERDICT [REMARQUE]   juste, partiel ou faux, après lecture de la réponse.
  bilan                taux de réponses justes, refus attendus, chiffres non retrouvés, tokens.
  --serie AAAA-MM-JJ   agit sur une série existante plutôt que celle du jour (l'ancienne réponse reste dans « precedentes »).

Les réponses sont écrites dans `.runtime/cerveau/evaluation-nina/<date>.json` et `.md` (hors Git), jamais dans l'historique de /nina.
Usage : .runtime/rag-venv/bin/python ops/evaluer-nina.py controle
"""
import argparse
from datetime import date
import json
from pathlib import Path
import re
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from coordination import evaluation_nina, nina  # noqa: E402

DOSSIER = evaluation_nina.DOSSIER
VERDICTS = evaluation_nina.VERDICTS
# Un refus se reconnaît à l'aveu explicite que la donnée manque.
REFUS = re.compile(r'non branch|pas encore|pas branch|aucune donn|ne dispose|pas disponible|indisponible|absent|ne figure pas|pas de donn|non renseign|manque', re.I)
questions = evaluation_nina.questions


def outils_attendus():
    """L'outil qui porte la bonne réponse, repris de la mesure de couverture (étape 3)."""
    return evaluation_nina.OUTIL_ATTENDU


def controle():
    attendus, manques = outils_attendus(), []
    for ident, q in questions().items():
        appels = nina.aiguiller(q['question'])
        texte = nina.dossier(nina.executer(appels))
        outil = attendus.get(ident, ('?', {}))[0]
        noms = {a for a, _ in appels}
        # Refus : aucun outil ne doit répondre à la place ; une page retrouvée directement vaut trouver_page.
        present = outil == 'refus' or outil in noms or (outil == 'trouver_page' and 'plan_page' in noms)
        if not present:
            manques.append(ident)
        coupes = texte.count('[tronqué]')
        print(f"{ident} {'✓' if present else '✗'} attendu {outil:<22} dossier {len(texte):>6} car.{f' · {coupes} résultat(s) raccourci(s)' if coupes else ''} · "
              + ', '.join(a for a, _ in appels if a != 'rechercher'))
    print(json.dumps({'outil_attendu_present': f'{len(questions()) - len(manques)}/{len(questions())}', 'manquants': manques}, ensure_ascii=False))


SERIE = None  # --serie : une série existante ; sinon celle du jour


def chemin_serie(jour=None):
    return evaluation_nina.chemin_serie(jour or SERIE or date.today().isoformat())


def charger(jour=None):
    return evaluation_nina.charger(jour or SERIE or date.today().isoformat())


def enregistrer(serie, jour=None):
    evaluation_nina.enregistrer(serie, jour or SERIE or date.today().isoformat())


def tokens(usage):
    return (usage.get('input_tokens') or 0) + (usage.get('output_tokens') or 0)


def repondre(idents, plafond, refaire=False):
    serie, toutes = charger(), questions()
    cumul = sum(r['tokens'] for r in serie['reponses'].values())
    for ident in idents or list(toutes):
        if ident not in toutes:
            print(f'{ident} : question inconnue');continue
        if ident in serie['reponses'] and not refaire:
            continue
        if cumul >= plafond:
            print(f'Plafond atteint ({cumul} tokens) : série arrêtée, relancer pour reprendre.');break
        debut = time.monotonic()
        try:
            r = nina.repondre(toutes[ident]['question'])
        except Exception as exc:  # une question en échec n'arrête pas la série ; elle sera reprise au prochain lancement
            print(f'{ident} échec : {type(exc).__name__} : {str(exc)[:200]}');continue
        r['tokens'] = tokens(r['usage']);r['secondes'] = round(time.monotonic() - debut)
        if ident.startswith('G'):
            r['refus_detecte'] = bool(r['manquantes']) and bool(REFUS.search(r['reponse']))
        if ident in serie['reponses']:  # l'ancienne réponse est gardée à côté, pour comparer
            serie.setdefault('precedentes', {}).setdefault(ident, []).append(serie['reponses'][ident])
        serie['reponses'][ident] = r;cumul += r['tokens']
        enregistrer(serie)
        print(f"{ident} : {r['tokens']} tokens, {r['secondes']} s, chiffres non retrouvés : {r['chiffres_non_retrouves'] or 'aucun'} · cumul {cumul}")
    print(f'Série : {chemin_serie().with_suffix(".md")}')


def noter(ident, verdict, remarque):
    if verdict not in VERDICTS:
        raise SystemExit(f'Verdict attendu : {", ".join(VERDICTS)}')
    serie = charger()
    if ident not in serie['reponses']:
        raise SystemExit(f'{ident} : pas encore de réponse dans la série du jour')
    serie['reponses'][ident].update(verdict=verdict, remarque=remarque or '')
    enregistrer(serie);print(f'{ident} : {verdict}')


def bilan():
    serie = charger();reponses = serie['reponses']
    notes = [r['verdict'] for r in reponses.values() if r.get('verdict')]
    refus = {i: r.get('refus_detecte') for i, r in reponses.items() if i.startswith('G')}
    print(json.dumps({'reponses': f'{len(reponses)}/{len(questions())}', 'notees': len(notes),
                      'justes': notes.count('juste'), 'partielles': notes.count('partiel'), 'fausses': notes.count('faux'),
                      'taux_juste': f"{100 * notes.count('juste') / len(notes):.0f} %" if notes else None,
                      'refus_detectes': refus, 'avec_chiffres_non_retrouves': [i for i, r in reponses.items() if r['chiffres_non_retrouves']],
                      'tokens_total': sum(r['tokens'] for r in reponses.values()),
                      'tokens_moyen': round(sum(r['tokens'] for r in reponses.values()) / len(reponses)) if reponses else None}, ensure_ascii=False, indent=1))


def main():
    global SERIE
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--serie')
    sous = parser.add_subparsers(dest='commande', required=True)
    sous.add_parser('controle')
    r = sous.add_parser('repondre');r.add_argument('idents', nargs='*');r.add_argument('--plafond', type=int, default=400000);r.add_argument('--refaire', action='store_true')
    n = sous.add_parser('noter');n.add_argument('ident');n.add_argument('verdict');n.add_argument('remarque', nargs='?')
    sous.add_parser('bilan')
    a = parser.parse_args()
    SERIE = a.serie
    if a.commande == 'controle':
        controle()
    elif a.commande == 'repondre':
        repondre([i.upper() for i in a.idents], a.plafond, a.refaire)
    elif a.commande == 'noter':
        noter(a.ident.upper(), a.verdict, a.remarque)
    else:
        bilan()


if __name__ == '__main__':
    main()
