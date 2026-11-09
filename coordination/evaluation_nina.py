"""Évaluation de Nina sur les questions de référence : lecture des séries et validation par l'utilisateur.

Le banc `ops/evaluer-nina.py` écrit les séries dans `.runtime/cerveau/evaluation-nina/<date>.json` (hors Git).
Ce module les lit pour l'onglet « Évaluation de Nina » du Cerveau SEO : question, attendu, cheminement, réponse, verdicts.
Le verdict noté par le banc est une proposition (de Claude) ; seul le verdict de l'utilisateur, enregistré à part, valide.
Aucun modèle n'est appelé ici : l'aiguillage rejoué pour séparer les deux tours est déterministe.
"""
from datetime import datetime, timezone
import json
import os
import re
import statistics

from coordination import cerveau

QUESTIONS = cerveau.ROOT / '.runtime/lbt/questions_reference.md'
DOSSIER = cerveau.DOSSIER / 'evaluation-nina'
VERDICTS = ('juste', 'partiel', 'faux')
SERIE = re.compile(r'^\d{4}-\d{2}-\d{2}$')
# L'outil qui porte la bonne réponse, établi à l'étape 3 (couverture) ; « refus » : la donnée n'existe pas.
OUTIL_ATTENDU = {
    'A1': ('plan_page', {'route': '/'}), 'A2': ('pages', {'niveau': 'Pilier'}), 'A3': ('plan_page', {'route': '/plateaux-aperitifs/'}),
    'A4': ('silos', {}), 'A5': ('pages', {'silo': 'yachting'}), 'A6': ('plan_page', {'route': '/traiteur-haut-de-gamme/'}), 'A7': ('pages', {'porte': 'Support'}),
    'B1': ('plan_page', {'route': '/plateaux-aperitifs/planches-apero/'}), 'B2': ('mot_cle', {'texte': 'traiteur buffet anniversaire'}),
    'B3': ('mots_cles_sans_page', {'limite': 10}), 'B4': ('cannibalisation', {}), 'B5': ('mot_cle', {'texte': 'plateau de fromage'}),
    'B6': ('mots_cles', {'volume_min': 500, 'kd_max': 19, 'intention': 'Transactional'}), 'B7': ('decisions_mots_cles', {}),
    'B8': ('trouver_page', {'texte': 'planche apero'}), 'C1': ('regles', {}), 'C2': ('plan_page', {'route': '/traiteur-nice/'}), 'C3': ('orphelines', {}),
    'C4': ('profondeur', {}), 'C5': ('liens_hors_silo', {}), 'C6': ('ancres_vers', {'route': '/plateaux-aperitifs/'}),
    'D1': ('concurrent_sans_page', {'domaine': 'toutetbon.fr'}), 'D2': ('pages_concurrentes', {'domaine': 'firmin-traiteur.com'}), 'D3': ('concurrents', {}),
    'D4': ('concurrent_sans_page', {'volume_min': 100}), 'E1': ('audit_site', {}), 'E2': ('audit_site', {}), 'E3': ('redirections_a_prevoir', {}),
    'F1': ('trouver_page', {'texte': 'apéro dînatoire'}), 'F2': ('plan_page', {'route': '/plateaux-aperitifs/plateaux-fromage/'}), 'F3': ('plan_page', {'route': '/plateaux-aperitifs/plateau-aperitif-festif/'}),
    'G1': ('refus', {'donnee': 'Search Console'}), 'G2': ('refus', {'donnee': 'catalogue'}), 'G3': ('refus', {'donnee': 'suivi de position'}),
}


def questions(chemin=None):
    """{id: {question, route, justification, section}} lu dans les tableaux Markdown des questions validées."""
    chemin = chemin or QUESTIONS
    lignes, section = {}, ''
    if not chemin.is_file():
        return lignes
    for ligne in chemin.read_text().splitlines():
        if ligne.startswith('## '):
            section = ligne[3:].strip()
        m = re.match(r'\|\s*([A-Z]\d+)\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|\s*(.*?)\s*\|', ligne)
        if m:
            lignes[m.group(1)] = {'question': m.group(2), 'route': m.group(3), 'justification': m.group(4), 'section': section}
    return lignes


MOIS = ('janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre')


def jour_fr(jour):
    """« 6 novembre 2026 » pour une série datée 2026-11-06."""
    a, m, j = (int(x) for x in jour.split('-'))
    return f'{j} {MOIS[m - 1]} {a}'


def series():
    """Les dates des séries enregistrées, la plus récente d'abord."""
    if not DOSSIER.is_dir():
        return []
    return sorted((p.stem for p in DOSSIER.glob('*.json') if SERIE.match(p.stem)), reverse=True)


def chemin_serie(jour):
    if not SERIE.match(jour or ''):
        raise ValueError('Série inconnue.')
    return DOSSIER / f'{jour}.json'


def charger(jour):
    chemin = chemin_serie(jour)
    return json.loads(chemin.read_text()) if chemin.is_file() else {'debut': datetime.now(timezone.utc).isoformat(), 'reponses': {}}


def _ligne_verdict(r):
    propose = f"{r.get('verdict') or 'à noter'}{' — ' + r['remarque'] if r.get('remarque') else ''}"
    v = r.get('validation')
    return f"Verdict proposé : {propose}" + (f"\n\nVerdict de l'utilisateur : {v['verdict']}{' — ' + v['remarque'] if v.get('remarque') else ''}" if v else '')


def enregistrer(serie, jour):
    """JSON de la série et sa lecture Markdown, écrits atomiquement, lisibles du seul utilisateur."""
    DOSSIER.mkdir(mode=0o700, parents=True, exist_ok=True)
    chemin = chemin_serie(jour)
    provisoire = chemin.with_suffix('.json.tmp')
    provisoire.write_text(json.dumps(serie, ensure_ascii=False, indent=1));provisoire.chmod(0o600);os.replace(provisoire, chemin)
    toutes = questions()
    blocs = [f"# Nina : questions de référence ({jour})\n"]
    for ident, r in serie['reponses'].items():
        q = toutes.get(ident, {})
        blocs.append(f"## {ident}. {q.get('question', '')}\n\nRoute attendue : {q.get('route', '?')} · {r['tokens']} tokens · "
                     f"chiffres non retrouvés : {', '.join(r['chiffres_non_retrouves']) or 'aucun'}"
                     + (f" · refus détecté : {'oui' if r.get('refus_detecte') else 'non'}" if ident.startswith('G') else '')
                     + f"\n\n{_ligne_verdict(r)}\n\n{r['reponse']}\n\n"
                     f"Sources : {'; '.join(r['sources'])}\n\nDonnées manquantes : {'; '.join(r['manquantes']) or 'aucune'}\n\n"
                     f"Outils : {', '.join(a['outil'] for a in r['appels'])}\n")
    md = chemin.with_suffix('.md');md.write_text('\n'.join(blocs));md.chmod(0o600)


def valider(jour, ident, verdict, remarque=''):
    """Le verdict de l'utilisateur, gardé à côté de la proposition ; il ne la remplace pas."""
    if verdict not in VERDICTS:
        raise ValueError(f'Verdict attendu : {", ".join(VERDICTS)}.')
    serie = charger(jour)
    if ident not in serie['reponses']:
        raise ValueError(f'{ident} : aucune réponse dans la série du {jour}.')
    serie['reponses'][ident]['validation'] = {'verdict': verdict, 'remarque': (remarque or '').strip()[:500],
                                              'le': datetime.now(timezone.utc).isoformat(timespec='seconds')}
    enregistrer(serie, jour)


def _appel(a, descriptions):
    return {'outil': a['outil'], 'parametres': a.get('parametres') or {}, 'description': descriptions.get(a['outil'], '')}


def _tours(question, appels):
    """Sépare l'aiguillage (premier tour, sans modèle) des outils demandés ensuite par Nina.
    L'aiguillage est rejoué ; s'il ne retombe plus sur le début enregistré (code ou données changés), on ne sépare pas."""
    from coordination import nina
    try:
        premier = [{'outil': o, 'parametres': p} for o, p in nina.aiguiller(question)]
    except Exception:
        return appels, [], False
    simples = [{'outil': a['outil'], 'parametres': a.get('parametres') or {}} for a in appels]
    if simples[:len(premier)] == premier:
        return appels[:len(premier)], appels[len(premier):], True
    return appels, [], False


def _attendu_present(ident, appels):
    outil = OUTIL_ATTENDU.get(ident, (None, {}))[0]
    if outil is None:
        return None
    noms = {a['outil'] for a in appels}
    return outil == 'refus' or outil in noms or (outil == 'trouver_page' and 'plan_page' in noms)


def vue(jour=None):
    """Tout ce que l'onglet affiche pour une série : bilan, puis chaque question groupée par section."""
    from coordination import nina, outils_seo
    disponibles = series()
    jour = jour if jour in disponibles else (disponibles[0] if disponibles else None)
    toutes = questions()
    if not jour:
        return {'serie': None, 'series': [], 'sections': [], 'bilan': None, 'questions_total': len(toutes)}
    serie = charger(jour)
    descriptions = {nom: d for nom, (_, d) in outils_seo.OUTILS.items()}
    precedentes = serie.get('precedentes', {})
    sections, index = [], {}
    for ident, q in toutes.items():
        r = serie['reponses'].get(ident)
        element = {'id': ident, **q, 'attendu': OUTIL_ATTENDU.get(ident), 'reponse': None}
        if r:
            premier, second, separe = _tours(q['question'], r.get('appels', []))
            # Les dates des exports (« 27 et 28 octobre 2026 ») ne sont admises par la vérification que depuis le 6 novembre :
            # une réponse enregistrée avant les signalait à tort. On les écarte ici, en le disant.
            signales = r.get('chiffres_non_retrouves') or []
            dates = [c for c in signales if not nina.chiffres_non_retrouves(c, nina.DATES)]
            element['reponse'] = {
                **r, 'chiffres_non_retrouves': [c for c in signales if c not in dates], 'chiffres_dates': dates, 'premier_tour': [_appel(a, descriptions) for a in premier], 'second_tour': [_appel(a, descriptions) for a in second],
                'tours_separes': separe, 'attendu_present': _attendu_present(ident, r.get('appels', [])),
                'cache': (r.get('usage') or {}).get('cached_input_tokens') or 0,
                'precedentes': precedentes.get(ident, [])}
        if q['section'] not in index:
            index[q['section']] = len(sections);sections.append({'titre': q['section'], 'questions': []})
        sections[index[q['section']]]['questions'].append(element)
    # Une série ne montre que les sections qu'elle a posées (une série thématique n'affiche pas 34 questions vides).
    sections = [s for s in sections if any(q['reponse'] for q in s['questions'])] or sections
    posees = sum(len(s['questions']) for s in sections)
    reponses = serie['reponses']
    proposes = [r.get('verdict') for r in reponses.values() if r.get('verdict')]
    valides = [r['validation']['verdict'] for r in reponses.values() if r.get('validation')]
    jetons = [r.get('tokens') or 0 for r in reponses.values()]
    refus = [i for i in reponses if i.startswith('G')]
    bilan = {'reponses': len(reponses), 'questions': posees,
             'proposes': {v: proposes.count(v) for v in VERDICTS}, 'a_noter': len(reponses) - len(proposes),
             'valides': {v: valides.count(v) for v in VERDICTS}, 'validees': len(valides),
             'tokens_total': sum(jetons), 'tokens_median': round(statistics.median(jetons)) if jetons else 0,
             'refus_nets': sum(1 for i in refus if reponses[i].get('refus_detecte')), 'refus_total': len(refus),
             'chiffres_douteux': [q['id'] for s in sections for q in s['questions'] if q['reponse'] and q['reponse']['chiffres_non_retrouves']],
             'dates_ecartees': [q['id'] for s in sections for q in s['questions'] if q['reponse'] and q['reponse']['chiffres_dates']],
             'reprises': sorted(precedentes)}
    return {'serie': jour, 'serie_fr': jour_fr(jour), 'series': [(d, jour_fr(d)) for d in disponibles], 'sections': sections, 'bilan': bilan, 'questions_total': len(toutes)}
