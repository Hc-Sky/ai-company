"""Ce que coûterait le travail des agents via l'API, plutôt qu'en tokens (demande de l'utilisateur du 17 novembre 2026).

Aujourd'hui tout passe par l'abonnement Codex de l'utilisateur : rien n'est facturé au token. Ce module estime, avec le
tarif public du modèle (tarifs_api.json, daté et sourcé), ce que chaque passage aurait coûté via l'API, puis les totaux
par semaine et une projection au rythme actuel. Il ne lit que ce qui est déjà mesuré : l'usage détaillé de chaque passage
(entrée, entrée en cache, sortie) que Paperclip et Codex renvoient. Rien n'est envoyé ni appelé.
"""
from datetime import date, datetime, timedelta
import json
from pathlib import Path
import sqlite3

from coordination import cerveau

TARIFS = json.loads(Path(__file__).with_name('tarifs_api.json').read_text())
PRIVE_AGENCE = Path(__file__).resolve().parents[1] / '.runtime/agence-seo/etapes'
SOURCES = {'agence': "Agence SEO (cycle de la semaine)", 'nina': "Questions à Nina", 'balises': "Balises écrites par Nina", 'textes': "Textes écrits par Nina"}


def _normaliser(u):
    """Usage Codex (input_tokens…) ou Paperclip (inputTokens…) → (entrée, dont cache, sortie)."""
    u = u or {}
    entree = u.get('input_tokens', u.get('inputTokens')) or 0
    cache = u.get('cached_input_tokens', u.get('cachedInputTokens')) or 0
    sortie = u.get('output_tokens', u.get('outputTokens')) or 0
    return entree, min(cache, entree), sortie


def cout(usage):
    """Coût estimé en dollars d'un passage : entrée hors cache, entrée en cache, sortie, au tarif du modèle."""
    entree, cache, sortie = _normaliser(usage)
    t = TARIFS['par_million']
    if entree > 272_000:  # au-delà, OpenAI double le prix de l'entrée
        t = {**t, **TARIFS['au_dela_de_272k_entree']}
    return ((entree - cache) * t['entree'] + cache * t['entree_cache'] + sortie * t['sortie']) / 1_000_000


def _jour(texte):
    try:
        return datetime.fromisoformat((texte or '').replace('Z', '+00:00')).date()
    except ValueError:
        return None


def passages(chemin=None, prive=PRIVE_AGENCE):
    """Chaque appel mesuré : {'jour', 'source', 'tokens', 'cout'}."""
    lignes = []
    def ajouter(jour, source, usage):
        entree, _c, sortie = _normaliser(usage)
        if jour and (entree or sortie):
            lignes.append({'jour': jour, 'source': source, 'tokens': entree + sortie, 'cout': cout(usage)})
    try:
        with cerveau.connecter(chemin or cerveau.BASE) as db:
            for ident, debut in db.execute('SELECT id, debut FROM agence_etape'):
                f = Path(prive) / ident / 'etat.json'
                if f.is_file():
                    for pas in (json.loads(f.read_text()).get('steps') or {}).values():
                        ajouter(_jour(debut), 'agence', pas.get('usage'))
            for table, source in (('nina_echange', 'nina'), ('redaction_lot', 'balises'), ('contenu_lot', 'textes')):
                try:
                    for usage, debut in db.execute(f'SELECT usage, debut FROM {table} WHERE usage IS NOT NULL'):
                        ajouter(_jour(debut), source, json.loads(usage))
                except sqlite3.OperationalError:
                    continue
    except (OSError, sqlite3.Error, ValueError):
        return []
    return lignes


def _lundi(j):
    return j - timedelta(days=j.weekday())


def resume(chemin=None, aujourdhui=None, semaines=8, prive=PRIVE_AGENCE):
    """Totaux et projections pour la page Statistiques.
    - par_semaine : les `semaines` dernières semaines (lundi → dimanche), coût et tokens ;
    - cette_semaine, trente_jours ; par_source (30 jours) ;
    - projection : moyenne des 4 dernières semaines complètes, ramenée au mois (× 52/12) et à l'année (× 52)."""
    aujourdhui = aujourdhui or date.today()
    lignes = passages(chemin, prive)
    debut = _lundi(aujourdhui) - timedelta(weeks=semaines - 1)
    par_semaine = []
    for i in range(semaines):
        lundi = debut + timedelta(weeks=i)
        dedans = [l for l in lignes if lundi <= l['jour'] < lundi + timedelta(days=7)]
        par_semaine.append({'lundi': lundi.isoformat(), 'cout': sum(l['cout'] for l in dedans), 'tokens': sum(l['tokens'] for l in dedans)})
    completes = par_semaine[-5:-1]  # les 4 semaines complètes avant celle en cours
    moyenne = sum(s['cout'] for s in completes) / len(completes) if completes else 0
    recents = [l for l in lignes if l['jour'] > aujourdhui - timedelta(days=30)]
    par_source = sorted(({'source': SOURCES[k], 'cout': sum(l['cout'] for l in recents if l['source'] == k), 'tokens': sum(l['tokens'] for l in recents if l['source'] == k)}
                         for k in SOURCES), key=lambda s: -s['cout'])
    return {'tarif': TARIFS, 'par_semaine': par_semaine, 'cette_semaine': par_semaine[-1], 'trente_jours': {'cout': sum(l['cout'] for l in recents), 'tokens': sum(l['tokens'] for l in recents)},
            'par_source': [s for s in par_source if s['tokens']], 'total': {'cout': sum(l['cout'] for l in lignes), 'tokens': sum(l['tokens'] for l in lignes), 'appels': len(lignes)},
            'projection': {'semaine': moyenne, 'mois': moyenne * 52 / 12, 'annee': moyenne * 52}, 'cycle': dernier_cycle(chemin, prive)}


def dernier_cycle(chemin=None, prive=PRIVE_AGENCE):
    """Le dernier cycle complet de l'agence (planning fait) : sa semaine, son coût, et ce que ce rythme ferait par mois et par an.
    C'est la projection « en régime normal », sans les travaux ponctuels (rédaction en masse, questions)."""
    try:
        with cerveau.connecter(chemin or cerveau.BASE) as db:
            r = db.execute("SELECT semaine FROM agence_cycle WHERE statut='planifie' ORDER BY semaine DESC LIMIT 1").fetchone()
    except sqlite3.Error:
        return None
    if not r:
        return None
    c = cout_agence_semaine(r[0], chemin, prive)
    return {'semaine': r[0], 'cout': c, 'mois': c * 52 / 12, 'annee': c * 52}


def cout_agence_semaine(semaine, chemin=None, prive=PRIVE_AGENCE):
    """Coût estimé d'un cycle de l'agence (tous ses passages de la semaine préparée)."""
    total = 0.0
    try:
        with cerveau.connecter(chemin or cerveau.BASE) as db:
            for (ident,) in db.execute('SELECT id FROM agence_etape WHERE semaine=?', (semaine,)):
                f = Path(prive) / ident / 'etat.json'
                if f.is_file():
                    total += sum(cout(p.get('usage')) for p in (json.loads(f.read_text()).get('steps') or {}).values())
    except (OSError, sqlite3.Error, ValueError):
        return 0.0
    return total
