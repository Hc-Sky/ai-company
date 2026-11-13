"""Back-office du site de La Belle Table (onglet « Site » du portail), demandé par l'utilisateur le 13 novembre 2026.

L'équipe pilote le site sans Git : liste des pages, publier ou retirer, modifier les textes, les plateaux du catalogue, puis
« Mettre en ligne ». Chaque action est une décision du cerveau (comme les validations de l'onglet Contenus) : la
reconstruction l'applique, le plan exporté (seo/plan.json) la porte au site, Nina et la recette SEO la voient. Rien n'est
écrit dans le code du site.
"""
import json
import os
import subprocess
import threading
from datetime import date, datetime, timezone
from pathlib import Path

from coordination import cerveau, plan_site, referentiel

SITE = plan_site.SORTIE.parents[1]
# Blocs de texte de chaque gabarit, tels que le site les affiche (titre du bloc → texte de la décision « contenu »).
TEXTES = {'HomePage': ['La Belle Table'], 'PillarPage': ['Bien choisir'], 'CategoryPage': ['À savoir'], 'CityPage': ['Où nous livrons', 'Votre traiteur sur place'],
          'ContentPage': ['En détail'], 'LightPage': ['En bref'], 'GuidePage': ['L’article'], 'StaticPage': ['Notre maison']}
SANS_FAQ = {'GalleryPage', 'QuoteFormPage', 'StaticPage', 'LegalPage', 'ProductPage', 'LightPage'}
VERROU = threading.Lock()
JOURNAL = Path(__file__).resolve().parents[1] / '.runtime/site/mise-en-ligne.json'


def _note(action):
    return f"{action} dans le back-office du site le {date.today().isoformat()}."


def _decisions(db, genre):
    try:
        return {r['cle']: json.loads(r['valeur']) for r in db.execute('SELECT cle, valeur FROM decision WHERE genre=?', (genre,))}
    except Exception:
        return {}


def reconstruire(chemin=None):
    """Applique les décisions et réécrit le plan du site ; le site local (serveur de développement) se met à jour seul."""
    with VERROU:
        referentiel.construire(chemin or cerveau.BASE)
        return plan_site.ecrire(chemin=chemin)


def pages(chemin=None):
    """Toutes les pages du plan et leur état : en ligne, retirée, fusionnée (avec sa page principale), textes présents ou non."""
    with cerveau.connecter(chemin or cerveau.BASE) as db:
        lignes = [dict(r) for r in db.execute("SELECT route, titre, gabarit, parent, silo, statut, optionnelle, publication, h1, title, description FROM ref_page "
                                              "WHERE statut IN ('a_construire', 'fusionnee') ORDER BY route")]
        contenus = _decisions(db, 'contenu');fusions = _decisions(db, 'fusion')
    for p in lignes:
        if p['statut'] == 'fusionnee':
            p['etat'], p['dans'] = 'fusionnee', (fusions.get(p['route']) or {}).get('dans')
        elif p['optionnelle']:
            p['etat'] = 'en_attente'
        else:
            p['etat'] = 'retiree' if p['publication'] == 'plus_tard' else 'en_ligne'
        c = contenus.get(p['route']) or {}
        attendus = TEXTES.get(p['gabarit'], [])
        ecrits = {t.get('titre') for t in c.get('textes', []) if t.get('texte')}
        p['textes_complets'] = p['gabarit'] in ('ProductPage', 'LegalPage') or ((bool(c.get('chapo')) or p['gabarit'] == 'HomePage') and all(t in ecrits for t in attendus))  # l'accueil n'a pas de chapô
        p['balises_completes'] = bool(p['h1'] and p['title'] and p['description'])
    return lignes


TYPES = {'HomePage': 'Accueil', 'PillarPage': 'Pilier', 'CategoryPage': 'Catégorie', 'ContentPage': 'Page', 'LightPage': 'Page courte', 'CityPage': 'Ville',
         'GuidePage': 'Guide', 'ProductPage': 'Fiche produit', 'StaticPage': 'À propos', 'FaqPage': 'FAQ', 'GalleryPage': 'Galerie', 'QuoteFormPage': 'Devis', 'LegalPage': 'Légal'}


# Ordre de navigation d'un visiteur : l'accueil, le menu de gauche à droite, puis le bas de page (guides, informations,
# pages légales). Dans une rubrique, les sous-pages suivent l'ordre des liens de leur page parente (menus, cartes).
SECTIONS = [('/', 'Accueil'), ('/plateaux-aperitifs/', None), ('/traiteur-entreprise/', None), ('/brunch/', None), ('/anniversaire/', None),
            ('/noel-reveillon/', None), ('/zones-livrees/', None), ('/devis-et-tarifs/', None), ('/en/yacht-provisioning/', 'Yachting (EN)'),
            ('guides', 'Guides'), ('infos', 'Informations'), ('legal', 'Pages légales')]
PAR_GABARIT = {'GuidePage': 'guides', 'StaticPage': 'infos', 'FaqPage': 'infos', 'GalleryPage': 'infos', 'QuoteFormPage': 'infos', 'LegalPage': 'legal'}
ORDRE_INFOS = ['/a-propos/', '/faq/', '/galerie/', '/devis/']


def _section(p, parents):
    if p['route'] == '/':
        return '/'
    if p['gabarit'] in PAR_GABARIT:
        return PAR_GABARIT[p['gabarit']]
    r, vues = p['route'], set()
    while parents.get(r) not in (None, '/') and r not in vues:  # remonter jusqu'à la page sous l'accueil
        vues.add(r);r = parents[r]
    return r


def _arbre(liste, rang_lien):
    """Pages dans l'ordre de navigation (parent puis enfants, fiches produit après les catégories), avec leur profondeur."""
    routes = {p['route'] for p in liste}
    enfants = {}
    for p in liste:
        enfants.setdefault(p['parent'] if p['parent'] in routes and p['parent'] != p['route'] else None, []).append(p)
    ordre = []

    def cle(x):
        infos = ORDRE_INFOS.index(x['route']) if x['route'] in ORDRE_INFOS else len(ORDRE_INFOS)
        return (x['gabarit'] == 'ProductPage', infos, rang_lien.get((x['parent'], x['route']), 10 ** 9), x['titre'] or '')

    def descendre(parent, niveau):
        for p in sorted(enfants.get(parent, []), key=cle):
            ordre.append({**p, 'niveau': niveau});descendre(p['route'], niveau + 1)
    descendre(None, 0)
    return ordre


def vue(chemin=None):
    toutes = pages(chemin)
    with cerveau.connecter(chemin or cerveau.BASE) as db:
        rang_lien = {}
        for i, (d, a) in enumerate(db.execute('SELECT depart, arrivee FROM ref_lien ORDER BY rowid')):
            rang_lien.setdefault((d, a), i)
        titres = dict(db.execute("SELECT route, titre FROM ref_page").fetchall())
    for p in toutes:
        p['type'] = TYPES.get(p['gabarit'], p['gabarit'])
        p['a_completer'] = p['etat'] != 'fusionnee' and not (p['textes_complets'] and p['balises_completes'])
    visibles = [p for p in toutes if p['etat'] != 'fusionnee']
    parents = {p['route']: p['parent'] for p in visibles}
    groupes = {}
    for p in visibles:
        groupes.setdefault(_section(p, parents), []).append(p)
    rang = {k: i for i, (k, _n) in enumerate(SECTIONS)}
    noms = {k: n or titres.get(k, k) for k, n in SECTIONS}
    ordre = sorted(groupes, key=lambda k: (rang.get(k, len(rang)), titres.get(k, k)))
    compte = {e: sum(p['etat'] == e for p in toutes) for e in ('en_ligne', 'retiree', 'fusionnee', 'en_attente')}
    compte['a_completer'] = sum(p['a_completer'] and p['etat'] == 'en_ligne' for p in toutes)
    return {'groupes': [(noms.get(k) or titres.get(k, k), _arbre(groupes[k], rang_lien)) for k in ordre], 'fusionnees': [p for p in toutes if p['etat'] == 'fusionnee'],
            'compte': compte, 'produits': produits(chemin), 'mise_en_ligne': derniere_mise_en_ligne()}


def photo(pid):
    """Vignette d'un plateau, prise dans le site (public/plateaux/<id>/photo-480.webp)."""
    if not pid.replace('-', '').isalnum():
        return None
    f = SITE / 'public/plateaux' / pid / 'photo-480.webp'
    return f if f.is_file() else None


def page(route, chemin=None):
    """Une page et tout ce qui s'y édite : nom de navigation, balises, chapô, textes de son gabarit, questions."""
    route = referentiel.route(route)
    with cerveau.connecter(chemin or cerveau.BASE) as db:
        r = db.execute('SELECT * FROM ref_page WHERE route=?', (route,)).fetchone()
        if not r:
            raise ValueError('Page inconnue.')
        p = dict(r);c = _decisions(db, 'contenu').get(route) or {}
    ecrits = {t.get('titre'): t.get('texte', '') for t in c.get('textes', [])}
    titres = TEXTES.get(p['gabarit'], []) + [t for t in ecrits if t not in TEXTES.get(p['gabarit'], [])]
    p['chapo'] = c.get('chapo', '')
    p['textes'] = [{'titre': t, 'texte': ecrits.get(t, '')} for t in titres]
    p['faq'] = '\n\n'.join(f"Q : {q['question']}\nR : {q['reponse']}" for q in c.get('faq', []))
    p['avec_faq'] = p['gabarit'] not in SANS_FAQ
    p['type'] = TYPES.get(p['gabarit'], p['gabarit'])
    p['etat'] = next((x['etat'] for x in pages(chemin) if x['route'] == route), 'en_ligne')
    return p


def enregistrer_page(route, champs, chemin=None):
    """Écrit les décisions de la page (titre, h1, title, description, contenu) puis reconstruit. Un champ vidé n'efface rien."""
    from coordination import contenus_seo
    route = referentiel.route(route);base = chemin or cerveau.BASE
    actuelle = page(route, chemin)
    note = _note('Modifié')
    for genre in ('titre', 'h1', 'title', 'description'):
        v = ' '.join((champs.get(genre) or '').split())
        if v and v != (actuelle.get(genre) or ''):
            referentiel.decider(genre, route, v, note, base)
    textes = [{'titre': t, 'texte': (x or '').replace('\r\n', '\n').strip()} for t, x in zip(champs.get('bloc', []), champs.get('texte', []))]
    contenu = {'chapo': ' '.join((champs.get('chapo') or '').split()), 'textes': [t for t in textes if t['texte']],
               'faq': contenus_seo.lire_faq(champs.get('faq') or '')}
    ancien = {'chapo': actuelle['chapo'], 'textes': [t for t in actuelle['textes'] if t['texte']], 'faq': contenus_seo.lire_faq(actuelle['faq'])}
    if contenu != ancien and (contenu['chapo'] or contenu['textes'] or contenu['faq']):
        referentiel.decider('contenu', route, contenu, note, base)
    return reconstruire(chemin)


def publier(route, chemin=None):
    referentiel.decider('publication', referentiel.route(route), 'lancement', _note('Publiée'), chemin or cerveau.BASE)
    return reconstruire(chemin)


def retirer(route, chemin=None):
    route = referentiel.route(route)
    if route == '/':
        raise ValueError('L’accueil ne se retire pas.')
    referentiel.decider('publication', route, 'plus_tard', _note('Retirée'), chemin or cerveau.BASE)
    return reconstruire(chemin)


def rouvrir(route, chemin=None):
    """Annule la fusion d'une page : elle redevient une page à part entière, avec ses textes validés s'il y en a."""
    if not referentiel.retirer_decision('fusion', referentiel.route(route), chemin or cerveau.BASE):
        raise ValueError('Cette page n’est pas fusionnée.')
    return reconstruire(chemin)


def produits(chemin=None):
    """Les plateaux du catalogue, avec leurs corrections et ceux retirés du site."""
    with cerveau.connecter(chemin or cerveau.BASE) as db:
        try:
            en_ligne = {r['id']: dict(r) for r in db.execute('SELECT id, nom, prix_ttc, quantite, convives, composition, photo FROM ref_produit ORDER BY rowid')}
        except Exception:
            return []
        corrections = _decisions(db, 'produit')
    liste = list(en_ligne.values())
    for p in liste:
        p['en_ligne'] = True
    for pid, v in corrections.items():
        if v.get('en_ligne') is False and pid not in en_ligne:
            liste.append({'id': pid, 'nom': v.get('nom') or pid, 'prix_ttc': v.get('prix_ttc'), 'quantite': v.get('quantite'), 'convives': v.get('convives'),
                          'composition': v.get('composition'), 'photo': None, 'en_ligne': False})
    return liste


def enregistrer_produit(pid, champs, chemin=None):
    """Corrections d'un plateau (décision « produit ») ; le prix s'écrit « 104,50 ». Puis reconstruction."""
    base = chemin or cerveau.BASE
    with cerveau.connecter(base) as db:
        actuel = _decisions(db, 'produit').get(pid, {})
        connu = db.execute('SELECT * FROM ref_produit WHERE id=?', (pid,)).fetchone()
    if not connu and not actuel:
        raise ValueError('Plateau inconnu.')
    v = dict(actuel)
    for champ in ('nom', 'quantite', 'convives', 'composition'):
        texte = ' '.join((champs.get(champ) or '').split())
        if texte:
            v[champ] = texte
    prix = (champs.get('prix_ttc') or '').replace('€', '').replace(' ', '').replace(',', '.')
    if prix:
        try:
            v['prix_ttc'] = round(float(prix), 2)
        except ValueError:
            raise ValueError('Prix illisible : écrivez par exemple 104,50.')
        if not 0 < v['prix_ttc'] < 10000:
            raise ValueError('Prix hors limites.')
    v['en_ligne'] = champs.get('en_ligne') == 'oui'
    if not connu:  # plateau retiré : garder ses valeurs pour qu'il revienne tel quel
        v.setdefault('nom', pid)
    referentiel.decider('produit', pid, v, _note('Modifié' if v['en_ligne'] else 'Retiré du site'), base)
    return reconstruire(chemin)


def derniere_mise_en_ligne():
    try:
        return json.loads(JOURNAL.read_text())
    except (OSError, ValueError):
        return None


def mettre_en_ligne(chemin=None, executer=subprocess.run):
    """Reconstruit le cerveau, réécrit le plan, construit le site et passe la recette SEO (npm run verifier). Le site est alors
    prêt à déployer ; le déploiement lui-même se branchera ici quand l'hébergement sera décidé (crochet de Vercel)."""
    from coordination import recherche
    debut = datetime.now(timezone.utc)
    bilan = reconstruire(chemin)
    recherche.construire_fiches(chemin or cerveau.BASE)
    r = executer(['npm', 'run', 'verifier'], cwd=SITE, capture_output=True, text=True, timeout=600,
                 env={**os.environ, 'PATH': f"{SITE / 'node_modules/.bin'}:/opt/homebrew/bin:/usr/local/bin:{os.environ.get('PATH', '')}"})
    sortie = (r.stdout or '') + (r.stderr or '')
    lignes = [l for l in sortie.splitlines() if l.startswith(('Recette', 'À faire', 'Aucune erreur', '- /', '- ')) or 'erreur' in l.lower()][-25:]
    resultat = {'le': debut.isoformat(timespec='seconds'), 'ok': r.returncode == 0, 'pages': bilan['au_lancement'], 'resume': lignes,
                'deploiement': 'à brancher (hébergement à décider)'}
    JOURNAL.parent.mkdir(parents=True, exist_ok=True)
    JOURNAL.write_text(json.dumps(resultat, ensure_ascii=False, indent=1))
    return resultat
