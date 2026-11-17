"""Agence SEO, lot 2 : l'analyste et la veille du dimanche, qui alimentent le planning de Nina (docs/AGENCE_SEO.md).

- Analyste (Nina, agent « SEO IA »), dimanche 19 h : le superviseur calcule sans modèle les chiffres de la semaine
  (Search Console, détecteurs, mesures J+7/14/21, pages de l'agence) ; Nina les interprète avec son rapport précédent.
  Un chiffre absent des données est signalé, jamais corrigé en silence.
- Veille (agent « Recherche concurrentielle IA »), la nuit : concurrents et positions du cerveau, rapport de la semaine
  précédente (mémoire), recherche web publique en lecture seule ; chaque observation cite son URL. S'inspirer, jamais copier.

Ces rapports sont des sources pour le planning, jamais des autorisations : un sujet hors de l'architecture validée est
noté comme proposition, il n'est pas produit.
"""
from datetime import date, timedelta
import json
import re

from coordination import agence_seo as a, nina, outils_seo as o

TABLE = '''CREATE TABLE IF NOT EXISTS agence_rapport(semaine TEXT NOT NULL, genre TEXT NOT NULL, contenu TEXT NOT NULL, donnees TEXT, alertes TEXT,
  cree_le TEXT NOT NULL, PRIMARY KEY(semaine, genre));
CREATE TABLE IF NOT EXISTS agence_retenue(semaine TEXT NOT NULL, indice INTEGER NOT NULL, action TEXT NOT NULL, pourquoi TEXT, retenue_le TEXT NOT NULL,
  PRIMARY KEY(semaine, indice));'''
RETENUES_JOURS = 21  # une recommandation retenue reste dans la consigne de Nina trois semaines
URL = re.compile(r'https://[^\s<>"\')\]]+')
LISTE_MAX = 8


def connecter(chemin=None):
    db = a.connecter(chemin);db.executescript(TABLE)
    return db


def rapport(semaine, genre, chemin=None):
    with connecter(chemin) as db:
        r = db.execute('SELECT * FROM agence_rapport WHERE semaine=? AND genre=?', (semaine, genre)).fetchone()
    if not r:
        return None
    return {**dict(r), 'contenu': json.loads(r['contenu']), 'donnees': json.loads(r['donnees']) if r['donnees'] else None, 'alertes': json.loads(r['alertes'] or '[]')}


def precedent(semaine, genre, chemin=None):
    """Le dernier rapport du même genre avant cette semaine : la mémoire d'une semaine sur l'autre."""
    with connecter(chemin) as db:
        r = db.execute('SELECT semaine FROM agence_rapport WHERE genre=? AND semaine < ? ORDER BY semaine DESC LIMIT 1', (genre, semaine)).fetchone()
    return rapport(r['semaine'], genre, chemin) if r else None


def enregistrer(semaine, genre, contenu, donnees=None, alertes=None, chemin=None):
    with connecter(chemin) as db:
        db.execute('INSERT OR REPLACE INTO agence_rapport(semaine, genre, contenu, donnees, alertes, cree_le) VALUES(?,?,?,?,?,?)',
                   (semaine, genre, json.dumps(contenu, ensure_ascii=False), json.dumps(donnees, ensure_ascii=False, default=str) if donnees is not None else None,
                    json.dumps(alertes or [], ensure_ascii=False), a.maintenant()))


def _textes(valeurs, maximum=600, nombre=LISTE_MAX):
    return [a._texte(v, maximum) for v in (valeurs or [])[:nombre] if isinstance(v, str) and v.strip()]


# L'analyste -----------------------------------------------------------------------------------------------------------

def _semaine_gsc(db, jours=7):
    """Les 7 derniers jours de données contre les 7 d'avant : clics, impressions, position moyenne, pages et requêtes."""
    fin = db.execute('SELECT max(date) FROM gsc_ligne').fetchone()[0]
    if not fin:
        return None
    f = date.fromisoformat(fin)
    periodes = {'actuelle': ((f - timedelta(days=jours - 1)).isoformat(), fin), 'precedente': ((f - timedelta(days=2 * jours - 1)).isoformat(), (f - timedelta(days=jours)).isoformat())}
    sortie = {}
    for nom, (d, fi) in periodes.items():
        t = db.execute('SELECT sum(clics), sum(impressions), sum(position*impressions)/max(sum(impressions),1), count(DISTINCT route), count(DISTINCT requete) FROM gsc_ligne WHERE date BETWEEN ? AND ?', (d, fi)).fetchone()
        sortie[nom] = {'du': d, 'au': fi, 'clics': t[0] or 0, 'impressions': t[1] or 0, 'position': round(t[2], 1) if t[1] else None, 'pages': t[3], 'requetes': t[4]}
    d, fi = periodes['actuelle']
    sortie['pages'] = [dict(r) for r in db.execute('SELECT route, sum(clics) AS clics, sum(impressions) AS impressions, round(sum(position*impressions)/max(sum(impressions),1), 1) AS position '
                                                   'FROM gsc_ligne WHERE date BETWEEN ? AND ? GROUP BY route ORDER BY impressions DESC LIMIT 10', (d, fi))]
    sortie['requetes'] = [dict(r) for r in db.execute('SELECT requete, route, sum(clics) AS clics, sum(impressions) AS impressions, round(sum(position*impressions)/max(sum(impressions),1), 1) AS position '
                                                      'FROM gsc_ligne WHERE date BETWEEN ? AND ? GROUP BY requete, route ORDER BY impressions DESC LIMIT 15', (d, fi))]
    return sortie


def donnees_analyse(semaine, chemin=None):
    """Tout ce que l'analyste peut citer, calculé sans modèle. Rien d'autre n'est un fait."""
    from coordination import google_seo
    etat = google_seo.etat(chemin)
    with connecter(chemin) as db:
        semaine_gsc = _semaine_gsc(db) if etat['lignes'] else None
        agence = [dict(r) for r in db.execute("SELECT route, statut, publier_le, decide_le FROM agence_sujet WHERE statut IN ('valide', 'a_valider', 'refuse', 'abandonne') ORDER BY maj_le DESC LIMIT 12")]
    # Deux périodes égales qui tiennent dans l'historique réel : avec 14 jours de données, 7 contre 7 (sinon tout paraît « nouveau »).
    jours = 0
    if etat['lignes'] and etat['donnees_du'] and etat['donnees_au']:
        jours = min(28, ((date.fromisoformat(etat['donnees_au']) - date.fromisoformat(etat['donnees_du'])).days + 1) // 2)
    detecteurs = google_seo.detecteurs(jours=jours, chemin=chemin) if jours >= 1 else {'erreur': 'Search Console non branchée ou historique trop court'}
    detecteurs['jours_compares'] = jours
    for cle_d in ('opportunites', 'baisses', 'requetes_nouvelles', 'requetes_perdues', 'cannibalisation'):
        if isinstance(detecteurs.get(cle_d), list):
            detecteurs[cle_d] = detecteurs[cle_d][:10]
    if isinstance(detecteurs.get('pages_du_plan_jamais_vues'), list):  # le nouveau site n'est pas en ligne : un compte suffit
        detecteurs['pages_du_plan_jamais_vues'] = len(detecteurs['pages_du_plan_jamais_vues'])
    return {'semaine_preparee': semaine, 'search_console': {'etat': etat, 'semaine': semaine_gsc, 'detecteurs': detecteurs},
            'ga4': 'non installé sur le site', 'site': "le nouveau site n'est pas encore en ligne : les données viennent du site actuel labelle-table.com",
            'mesures_des_pages_publiees': o.mesures_modifications(chemin)[:10], 'pages_de_l_agence': agence}


def consigne_analyse(semaine, donnees, chemin=None):
    avant = precedent(semaine, 'analyse', chemin)
    return f'''{a._profil('metiers/SEO.md')}

# Agence SEO de La Belle Table : rapport de l'analyste, semaine du {semaine}

Tu es Nina, l'analyste SEO de l'agence. Chaque dimanche, tu lis les chiffres de la semaine, calculés par le superviseur, et tu écris le rapport que la stratège (toi, au planning) et la veille liront avant de choisir les pages de la semaine.

## Ta tâche
- « synthese » : 3 à 5 phrases, ce que la semaine dit vraiment, en chiffres cités.
- « chiffres » : 3 à 6 chiffres clés, chacun recopié des données (libellé, valeur, comparaison à la semaine précédente si elle existe).
- « ce_qui_marche », « ce_qui_ne_marche_pas » : constats tirés des données, 0 à 4 chacun.
- « opportunites » : requêtes ou pages à travailler (positions 8 à 20, requêtes nouvelles, baisses), avec le chiffre qui le justifie.
- « recommandations » : 1 à 4 actions pour le planning de la semaine, chacune avec son « pourquoi » chiffré.
- « suivi_precedent » : ce qui a changé depuis ton rapport précédent (ou « premier rapport »).
- « limites » : ce que les données ne permettent pas de dire (volume trop faible, GA4 absent, site non encore en ligne…).

Aucun chiffre inventé, extrapolé ou arrondi au-delà des données : chaque nombre que tu écris figure ci-dessous. Si les données sont trop maigres pour conclure, dis-le : c'est un résultat.

## Données de la semaine (superviseur, sans modèle)
{json.dumps(donnees, ensure_ascii=False, indent=1, default=str)}

## Ton rapport précédent
{json.dumps(avant['contenu'], ensure_ascii=False, indent=1) if avant else 'Aucun : premier rapport.'}
{a.REPONSE.format(nom='rapport.json')}
JSON : {{"synthese": "...", "chiffres": [{{"libelle": "...", "valeur": "...", "comparaison": "..."}}], "ce_qui_marche": ["..."], "ce_qui_ne_marche_pas": ["..."], "opportunites": [{{"cible": "...", "pourquoi": "..."}}], "recommandations": [{{"action": "...", "pourquoi": "..."}}], "suivi_precedent": "...", "limites": ["..."]}}
'''


def lire_analyse(donnees, reference):
    if not isinstance(donnees, dict) or not str(donnees.get('synthese') or '').strip():
        raise ValueError('Rapport de l’analyste hors format.')
    paires = lambda liste, k1, k2, n=6: [{k1: a._texte(x.get(k1), 300), k2: a._texte(x.get(k2), 600)} for x in (liste or [])[:n] if isinstance(x, dict) and x.get(k1)]
    r = {'synthese': a._texte(donnees['synthese'], 1500),
         'chiffres': [{'libelle': a._texte(x.get('libelle'), 200), 'valeur': a._texte(x.get('valeur'), 100), 'comparaison': a._texte(x.get('comparaison'), 300)}
                      for x in (donnees.get('chiffres') or [])[:6] if isinstance(x, dict) and x.get('libelle')],
         'ce_qui_marche': _textes(donnees.get('ce_qui_marche'), nombre=4), 'ce_qui_ne_marche_pas': _textes(donnees.get('ce_qui_ne_marche_pas'), nombre=4),
         'opportunites': paires(donnees.get('opportunites'), 'cible', 'pourquoi'), 'recommandations': paires(donnees.get('recommandations'), 'action', 'pourquoi', 4),
         'suivi_precedent': a._texte(donnees.get('suivi_precedent'), 800), 'limites': _textes(donnees.get('limites'), nombre=5)}
    douteux = nina.chiffres_non_retrouves(json.dumps(r, ensure_ascii=False), reference)
    return r, ([f"chiffre absent des données : {', '.join(douteux[:8])}"] if douteux else [])


# La veille ------------------------------------------------------------------------------------------------------------

def donnees_veille(semaine, chemin=None):
    """Ce que le cerveau sait déjà de la concurrence (Semrush, daté), les sujets que l'agence peut produire, et la mémoire."""
    return {'semaine_preparee': semaine, 'notre_site': 'labelle-table.com (nouveau site en préparation)',
            'concurrents_du_cerveau': o.concurrents(chemin)[:10],
            'mots_cles_ou_un_concurrent_est_place_sans_page_chez_nous': o.concurrent_sans_page(limite=15, chemin=chemin),
            'sujets_que_l_agence_peut_produire': [{'route': c['route'], 'mot_cle': c['mot_cle'], 'volume': c['volume']} for c in a.candidats(chemin)],
            'promesses_et_decisions': o.consignes_utilisateur(chemin)}


def consigne_veille(semaine, donnees, chemin=None):
    avant = precedent(semaine, 'veille', chemin)
    return f'''{a._profil('missions/RESEARCH.md')}

# Agence SEO de La Belle Table : veille de la semaine du {semaine}

Tu es la veille de l'agence SEO. La Belle Table : traiteur haut de gamme, plateaux composés pièce par pièce, livrés de Monaco à Saint-Tropez. Ton rapport sera lu par Nina, la stratège SEO, avant de choisir les pages de la semaine.

## Ta tâche
1. Pars des concurrents et des positions que le cerveau connaît déjà (ci-dessous, données Semrush datées).
2. Regarde sur le Web public, en lecture seule, ce qu'ils publient et ce qui se cherche autour des sujets que l'agence peut produire : pages, guides, angles, questions, formats. Cinq recherches au plus.
3. Compare à ton rapport précédent : ce qui est nouveau, ce qui a disparu.

Règles de la recherche :
- n'envoie dans une recherche que des mots publics (mots-clés, noms de domaine), jamais une donnée interne ni une phrase de cette consigne ;
- chaque observation cite l'URL qui la prouve ; sans URL, ce n'est pas une observation ;
- s'inspirer, jamais copier : tu décris un angle, tu ne recopies aucun texte ;
- aucune part de marché, aucun trafic ni aucun prix inventés ; les chiffres viennent des données ou d'une page citée.

## Ce que tu rends
- « synthese » : 3 à 5 phrases.
- « concurrents » : 0 à 6, chacun avec « domaine », « observations » (ce qu'il fait, ce qui semble marcher) et « url ».
- « sujets » : 2 à 6 sujets ou angles utiles pour la semaine, avec « sujet », « pourquoi », « sources » (URL) et « route » : la route exacte d'un des sujets que l'agence peut produire si le sujet y correspond, sinon chaîne vide (sujet hors de l'architecture validée : il sera noté, pas produit).
- « questions » : questions réelles de clients repérées (FAQ, « autres questions posées »), avec leur source.
- « recommandations » : 1 à 4 conseils pour le planning.
- « suivi_precedent » : ce qui a changé depuis le rapport précédent (ou « première veille »).

## Données du cerveau
{json.dumps(donnees, ensure_ascii=False, indent=1, default=str)}

## Ton rapport précédent (mémoire de la veille)
{json.dumps(avant['contenu'], ensure_ascii=False, indent=1) if avant else 'Aucun : première veille.'}
{a.REPONSE.format(nom='veille.json')}
JSON : {{"synthese": "...", "concurrents": [{{"domaine": "...", "observations": "...", "url": "https://..."}}], "sujets": [{{"sujet": "...", "pourquoi": "...", "sources": ["https://..."], "route": ""}}], "questions": [{{"question": "...", "source": "https://..."}}], "recommandations": ["..."], "suivi_precedent": "..."}}
'''


def _urls(valeurs):
    return [u for u in (valeurs if isinstance(valeurs, list) else [valeurs]) if isinstance(u, str) and URL.fullmatch(u.strip())][:4]


def lire_veille(donnees, routes_possibles):
    if not isinstance(donnees, dict) or not str(donnees.get('synthese') or '').strip():
        raise ValueError('Rapport de veille hors format.')
    alertes = []
    concurrents = []
    for c in (donnees.get('concurrents') or [])[:6]:
        if isinstance(c, dict) and c.get('domaine'):
            urls = _urls(c.get('url'))
            if not urls:
                alertes.append(f"observation sans URL écartée : {a._texte(c.get('domaine'), 80)}");continue
            concurrents.append({'domaine': a._texte(c['domaine'], 120), 'observations': a._texte(c.get('observations'), 800), 'url': urls[0]})
    sujets = []
    for s in (donnees.get('sujets') or [])[:6]:
        if not isinstance(s, dict) or not s.get('sujet'):
            continue
        route = a.referentiel.route(s['route']) if str(s.get('route') or '').strip() else ''
        sujets.append({'sujet': a._texte(s['sujet'], 300), 'pourquoi': a._texte(s.get('pourquoi'), 600), 'sources': _urls(s.get('sources')),
                       'route': route if route in routes_possibles else '', 'hors_architecture': route not in routes_possibles})
    questions = [{'question': a._texte(q.get('question'), 300), 'source': (_urls(q.get('source')) or [''])[0]}
                 for q in (donnees.get('questions') or [])[:LISTE_MAX] if isinstance(q, dict) and q.get('question')]
    r = {'synthese': a._texte(donnees['synthese'], 1500), 'concurrents': concurrents, 'sujets': sujets, 'questions': questions,
         'recommandations': _textes(donnees.get('recommandations'), nombre=4), 'suivi_precedent': a._texte(donnees.get('suivi_precedent'), 800)}
    if any(not s['sources'] for s in sujets):
        alertes.append('sujet sans source : à lire avec prudence')
    return r, alertes


# La page Rapport : semaines, recommandations retenues, rapport lu ------------------------------------------------------

def semaines(chemin=None):
    with connecter(chemin) as db:
        return [r[0] for r in db.execute('SELECT DISTINCT semaine FROM agence_rapport ORDER BY semaine DESC')]


def retenues(semaine=None, chemin=None, depuis=None):
    """Les recommandations retenues par l'utilisateur : d'une semaine, ou toutes celles des trois dernières semaines."""
    from datetime import datetime, timezone
    with connecter(chemin) as db:
        if semaine:
            return {r['indice']: dict(r) for r in db.execute('SELECT * FROM agence_retenue WHERE semaine=?', (semaine,))}
        limite = (depuis or datetime.now(timezone.utc)) - timedelta(days=RETENUES_JOURS)
        return [dict(r) for r in db.execute('SELECT * FROM agence_retenue WHERE retenue_le >= ? ORDER BY retenue_le', (limite.isoformat(),))]


def retenir(semaine, indice, chemin=None):
    """Retenir (ou ne plus retenir) une recommandation de l'analyste : elle entre dans la consigne du prochain planning."""
    r = rapport(semaine, 'analyse', chemin)
    recos = (r or {}).get('contenu', {}).get('recommandations') or []
    if not 0 <= indice < len(recos):
        raise ValueError('Recommandation inconnue.')
    with connecter(chemin) as db:
        if db.execute('SELECT 1 FROM agence_retenue WHERE semaine=? AND indice=?', (semaine, indice)).fetchone():
            db.execute('DELETE FROM agence_retenue WHERE semaine=? AND indice=?', (semaine, indice));return False
        db.execute('INSERT INTO agence_retenue(semaine, indice, action, pourquoi, retenue_le) VALUES(?,?,?,?,?)',
                   (semaine, indice, recos[indice]['action'], recos[indice].get('pourquoi'), a.maintenant()))
    return True


def a_lire(chemin=None):
    """1 si le dernier rapport de l'analyste n'a pas encore été ouvert (pastille du menu), sinon 0."""
    try:
        derniere = semaines(chemin)
    except Exception:
        return 0
    vu = _vu()
    return int(bool(derniere) and (not vu.is_file() or vu.read_text().strip() < derniere[0]))


def _vu():
    return a.PRIVE / 'rapport-vu'  # la dernière semaine dont l'utilisateur a ouvert le rapport


def marquer_lu(semaine):
    a.PRIVE.mkdir(parents=True, exist_ok=True)
    vu = _vu()
    if not vu.is_file() or vu.read_text().strip() < semaine:
        vu.write_text(semaine)


# Pour le planning de Nina ---------------------------------------------------------------------------------------------

def pour_planning(semaine, chemin=None):
    """Les rapports de la semaine, tels que Nina les lit avant de choisir ; un rapport absent est dit, pas deviné ;
    les recommandations que l'utilisateur a retenues passent en premier."""
    sortie = {}
    choisies = [{'action': r['action'], 'pourquoi': r['pourquoi']} for r in retenues(chemin=chemin)]
    if choisies:
        sortie['Recommandations retenues par l’utilisateur (à appliquer en priorité)'] = choisies
    for genre, nom in (('analyse', "Rapport de l'analyste"), ('veille', 'Rapport de veille')):
        r = rapport(semaine, genre, chemin)
        sortie[nom] = {**r['contenu'], 'alertes_du_superviseur': r['alertes']} if r else 'absent cette semaine (étape en échec ou pas encore faite)'
    return sortie


# Lecture visuelle du rapport (page « Rapport de la semaine ») ---------------------------------------------------------
# Les chiffres de la Search Console de la semaine et de la précédente, tels que l'analyste les a reçus (donnees) ; rien
# n'est recalculé ni interprété : on montre l'écart et son sens (pour la position, baisser est bon).
INDICATEURS = [('clics', 'Clics', 'haut'), ('impressions', 'Impressions', 'haut'), ('position', 'Position moyenne', 'bas'),
               ('requetes', 'Requêtes', 'haut'), ('pages', 'Pages vues dans Google', 'haut')]


def lecture(analyse):
    """{'indicateurs': [...], 'pages': [...], 'requetes': [...], 'du', 'au'} depuis les données de l'analyste, ou None."""
    sc = ((analyse or {}).get('donnees') or {}).get('search_console') or {}
    semaine = sc.get('semaine') or {}
    actuelle, precedente = semaine.get('actuelle'), semaine.get('precedente')
    if not actuelle:
        return None
    indicateurs = []
    for cle, libelle, bon in INDICATEURS:
        v, avant = actuelle.get(cle), (precedente or {}).get(cle)
        if v is None:
            continue
        ecart = None if avant is None else round(v - avant, 1)
        sens = 'egal' if not ecart else (('bon' if ecart > 0 else 'mauvais') if bon == 'haut' else ('bon' if ecart < 0 else 'mauvais'))
        indicateurs.append({'cle': cle, 'libelle': libelle, 'valeur': v, 'avant': avant, 'ecart': ecart, 'sens': sens,
                            'fleche': '→' if not ecart else ('↑' if ecart > 0 else '↓')})
    pages = sorted(semaine.get('pages') or [], key=lambda p: -(p.get('impressions') or 0))[:8]
    maxi = max([p.get('impressions') or 0 for p in pages] or [1]) or 1
    for p in pages:
        p['part'] = round(100 * (p.get('impressions') or 0) / maxi)
    requetes = sorted(semaine.get('requetes') or [], key=lambda q: -(q.get('impressions') or 0))[:8]
    return {'indicateurs': indicateurs, 'pages': pages, 'requetes': requetes, 'du': actuelle.get('du'), 'au': actuelle.get('au')}
