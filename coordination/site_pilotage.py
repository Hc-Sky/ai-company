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
          'ContentPage': ['En détail'], 'LightPage': ['En bref'], 'GuidePage': ['L’article'], 'StaticPage': ['Notre maison'],
          'LegalPage': ['']}  # texte juridique d'un seul tenant, sans intertitre (fourni par La Belle Table)
SANS_FAQ = {'GalleryPage', 'QuoteFormPage', 'StaticPage', 'LegalPage', 'ProductPage', 'LightPage'}
VERROU = threading.Lock()
JOURNAL = Path(__file__).resolve().parents[1] / '.runtime/site/mise-en-ligne.json'
ENVOI = JOURNAL.with_name('dernier-envoi.json')  # dernier envoi réussi sur le staging (le journal garde aussi les échecs)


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
        p['textes_complets'] = p['gabarit'] == 'ProductPage' or ((bool(c.get('chapo')) or p['gabarit'] in ('HomePage', 'LegalPage')) and all(t in ecrits for t in attendus))  # l'accueil et les pages légales n'ont pas de chapô
        p['balises_completes'] = bool(p['h1'] and p['title'] and p['description'])
        p['_contenu'], p['_ecrits'], p['_attendus'] = c, ecrits, attendus
    # Doublons de balises entre pages publiées : Google ne sait plus laquelle montrer.
    publiees = [p for p in lignes if p['etat'] == 'en_ligne']
    doublons = {k: {v for v in (p[k] for p in publiees) if v and sum(q[k] == v for q in publiees) > 1} for k in ('title', 'description', 'h1')}
    for p in lignes:
        p['problemes'] = problemes(p, p.pop('_contenu'), p.pop('_ecrits'), p.pop('_attendus'), doublons)
        p['alertes'] = p['problemes']  # l'éditeur les liste dans « À corriger » et mène au champ
    return lignes


# Ce qui mérite une correction, par type. Une page n'est « à corriger » que pour un vrai problème : rien d'esthétique ni d'arbitraire.
TYPES_PROBLEME = {'contenu': 'Contenu manquant', 'coherence': 'Cohérence', 'seo': 'SEO', 'visuel': 'Visuel'}
TITLE_MAX, DESCRIPTION_MIN, DESCRIPTION_MAX = 60, 70, 160  # au-delà, Google coupe ; en deçà, la description est trop pauvre


def problemes(p, contenu, ecrits=(), attendus=(), doublons=None):
    """Les problèmes d'une page : [{'type', 'champ', 'cle', 'phrase', 'extrait', 'raison'}], du plus bloquant au plus léger."""
    liste = []
    ajout = lambda type_, champ, cle, raison, phrase='', extrait='': liste.append({'type': type_, 'champ': champ, 'cle': cle, 'phrase': phrase, 'extrait': extrait, 'raison': raison})
    # Contenu manquant
    if p['gabarit'] == 'LegalPage' and not ecrits:
        ajout('contenu', 'Texte juridique', 'texte:', 'texte à fournir par La Belle Table')
    elif p['gabarit'] != 'ProductPage':
        if not contenu.get('chapo') and p['gabarit'] not in ('HomePage', 'LegalPage'):
            ajout('contenu', 'Chapô', 'chapo', 'introduction à écrire')
        for t in attendus:
            if t and t not in ecrits:
                ajout('contenu', f'Texte « {t} »', f'texte:{t}', 'texte à écrire')
    for cle, champ in (('h1', 'Titre de la page (H1)'), ('title', 'Titre dans Google'), ('description', 'Description dans Google')):
        if not p.get(cle):
            ajout('contenu', champ, cle, 'à écrire')
    # Cohérence : promesses que La Belle Table ne tient pas (pas de boutique ni de paiement en ligne pour l'instant)
    for a in alertes(p, contenu):
        liste.append({**a, 'type': 'coherence'})
    # SEO
    title, description = p.get('title') or '', p.get('description') or ''
    if len(title) > TITLE_MAX:
        ajout('seo', 'Titre dans Google', 'title', f'{len(title)} caractères : Google coupe au-delà de {TITLE_MAX}', extrait=title)
    if len(description) > DESCRIPTION_MAX:
        ajout('seo', 'Description dans Google', 'description', f'{len(description)} caractères : Google coupe au-delà de {DESCRIPTION_MAX}', extrait=description)
    elif 0 < len(description) < DESCRIPTION_MIN:
        ajout('seo', 'Description dans Google', 'description', f'{len(description)} caractères : trop courte pour donner envie de cliquer', extrait=description)
    if p['etat'] == 'en_ligne':
        for cle, champ in (('title', 'Titre dans Google'), ('description', 'Description dans Google'), ('h1', 'Titre de la page (H1)')):
            if p.get(cle) and p[cle] in (doublons or {}).get(cle, ()):
                ajout('seo', champ, cle, 'identique sur une autre page publiée', extrait=p[cle])
    return liste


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
        p['a_corriger'] = p['etat'] != 'fusionnee' and bool(p['problemes'])
        p['types_probleme'] = list(dict.fromkeys(x['type'] for x in p['problemes']))
        p['impact'] = impact(p['route'], toutes, chemin) if p['etat'] == 'en_ligne' else None
    visibles = [p for p in toutes if p['etat'] != 'fusionnee']
    parents = {p['route']: p['parent'] for p in visibles}
    groupes = {}
    for p in visibles:
        groupes.setdefault(_section(p, parents), []).append(p)
    rang = {k: i for i, (k, _n) in enumerate(SECTIONS)}
    noms = {k: n or titres.get(k, k) for k, n in SECTIONS}
    ordre = sorted(groupes, key=lambda k: (rang.get(k, len(rang)), titres.get(k, k)))
    compte = {e: sum(p['etat'] == e for p in toutes) for e in ('en_ligne', 'retiree', 'fusionnee', 'en_attente')}
    compte['a_corriger'] = sum(p['a_corriger'] and p['etat'] == 'en_ligne' for p in toutes)
    compte['par_type'] = {k: sum(k in p['types_probleme'] and p['etat'] == 'en_ligne' for p in toutes) for k in TYPES_PROBLEME}
    compte['visuel_plateaux'] = [x['nom'] for x in produits(chemin) if x.get('en_ligne') and not x.get('photo')]
    compte['par_type']['visuel'] = len(compte['visuel_plateaux'])
    return {'groupes': [(noms.get(k) or titres.get(k, k), _arbre(groupes[k], rang_lien)) for k in ordre], 'fusionnees': [p for p in toutes if p['etat'] == 'fusionnee'],
            'compte': compte, 'produits': produits(chemin), 'mise_en_ligne': derniere_mise_en_ligne(), 'non_envoyes': non_envoyes(chemin)}


def photo(pid):
    """Vignette d'un plateau, prise dans le site (public/plateaux/<id>/photo-480.webp)."""
    if not pid.replace('-', '').isalnum():
        return None
    for f in (SITE / 'public/plateaux' / pid / 'photo-480.webp', SITE / 'public/accueil/t-p5.jpg'):  # sans relief : la photo du site
        if f.is_file():
            return f
    return None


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
    toutes = pages(chemin);ici = next((x for x in toutes if x['route'] == route), None)
    p['etat'] = ici['etat'] if ici else 'en_ligne'
    p['impact'] = impact(route, toutes, chemin) if p['etat'] == 'en_ligne' else None  # interrupteur de l'éditeur
    p['alertes'] = ici['problemes'] if ici else alertes(p, c)  # « À corriger » de l'éditeur : contenu, cohérence, SEO
    return p


def enregistrer_page(route, champs, chemin=None, reconstruire_apres=True):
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
    return reconstruire(chemin) if reconstruire_apres else None


def etat_page(route, chemin=None):
    """L'état d'une page après une bascule, pour l'interrupteur de la liste : état, libellé, action suivante, non envoyés."""
    route = referentiel.route(route)
    p = next((x for x in pages(chemin) if x['route'] == route), None)
    if not p:
        raise ValueError('Page inconnue.')
    libelle = {'en_ligne': 'Publiée', 'retiree': 'Masquée', 'en_attente': 'Non publiée', 'fusionnee': 'Fusionnée'}[p['etat']]
    return {'route': route, 'etat': p['etat'], 'libelle': libelle, 'action': 'retirer' if p['etat'] == 'en_ligne' else 'publier',
            'non_envoyes': non_envoyes(chemin)['nombre']}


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
        p['relief'] = etat_relief(p['id'])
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


HORS_SITE = ('recherche', 'consigne')  # décisions qui ne changent pas le site publié


def _dernier_envoi():
    try:
        return json.loads(ENVOI.read_text())
    except (OSError, ValueError):
        return {}


def _en_attente(chemin=None):
    """Les décisions faites depuis le dernier envoi réussi, la plus récente par champ : [(genre, cle, apres, le)]."""
    depuis = _dernier_envoi().get('le')
    # L'historique est daté à l'heure locale (déclencheurs SQLite) ; l'envoi, en UTC.
    seuil = datetime.fromisoformat(depuis).astimezone().strftime('%Y-%m-%dT%H:%M:%S') if depuis else ''
    with cerveau.connecter(chemin or cerveau.BASE) as db:
        try:
            lignes = db.execute(f"SELECT genre, cle, apres, le FROM decision_historique WHERE le > ? AND genre NOT IN ({','.join('?' * len(HORS_SITE))}) "
                                'ORDER BY le DESC, id DESC', (seuil, *HORS_SITE)).fetchall()
        except Exception:  # base sans historique (jeux d'essai anciens)
            lignes = []
    vus, liste = set(), []
    for genre, cle_, apres, le in lignes:
        if (genre, cle_) not in vus:
            vus.add((genre, cle_));liste.append((genre, cle_, apres, le))
    return depuis, liste


def non_envoyes(chemin=None):
    """Changements du site (décisions) faits depuis le dernier envoi réussi sur le staging : {nombre, depuis}."""
    depuis, liste = _en_attente(chemin)
    return {'nombre': len(liste), 'depuis': depuis}


_CI = {'le': 0.0, 'valeur': None, 'en_cours': False}


def ci_staging(executer=subprocess.run, cache=8, attendre=True):
    """La dernière reconstruction du staging (CI du site sur master) : {etat: en_cours|ok|echec, le, url} ; None si GitHub ne répond pas.
    attendre=False (rendu d'une page) : rend la dernière valeur connue tout de suite et relit GitHub en arrière-plan (environ 1 s)."""
    import time
    if time.time() - _CI['le'] < cache:
        return _CI['valeur']
    if not attendre:
        connue = _CI['valeur']
        if not _CI['en_cours']:
            _CI['en_cours'] = True
            def relire():
                try:
                    ci_staging(executer, cache=0)
                finally:
                    _CI['en_cours'] = False
            threading.Thread(target=relire, daemon=True).start()
        return connue
    try:
        r = executer(['gh', 'run', 'list', '-R', DEPOT_SITE, '--workflow', 'ci-cd.yml', '--branch', 'master', '--limit', '1',
                      '--json', 'status,conclusion,createdAt,url'], capture_output=True, text=True, timeout=20)
        run = (json.loads(r.stdout) or [None])[0] if r.returncode == 0 else None
    except (OSError, ValueError, subprocess.TimeoutExpired):
        run = None
    valeur = {'etat': 'en_cours' if run['status'] != 'completed' else ('ok' if run['conclusion'] == 'success' else 'echec'),
              'le': run['createdAt'], 'url': run['url']} if run else None
    _CI.update(le=time.time(), valeur=valeur)
    return valeur


def publication(chemin=None, avec_ci=True, attendre=True):
    """La barre de publication du Site : changements en attente (nommés), dernier envoi, dernier contrôle, reconstruction."""
    from coordination import historique_site as h
    depuis, liste = _en_attente(chemin)
    with cerveau.connecter(chemin or cerveau.BASE) as db:
        noms = h._noms(db)
    changements = []
    for genre, cle_, apres, le in liste[:12]:
        if genre == 'publication':
            quoi = h.PUBLICATION.get(h._json(apres), 'Publication')
        else:
            quoi = h.CHAMPS.get(genre, genre) + (' (retiré)' if apres is None else '')
        changements.append({'nom': noms.get(cle_, cle_), 'quoi': quoi, 'heure': le[11:16], 'page': cle_ if cle_.startswith('/') else None})
    controle = derniere_mise_en_ligne() or {}
    return {'nombre': len(liste), 'changements': changements, 'autres': max(0, len(liste) - len(changements)), 'depuis': depuis,
            'adresse': _dernier_envoi().get('adresse') or STAGING,
            'controle': {'ok': controle.get('ok'), 'le': controle.get('le'), 'resume': controle.get('resume') or []} if controle else None,
            'ci': ci_staging(attendre=attendre) if avec_ci else None}


def impact(route, toutes=None, chemin=None):
    """Ce qui dépend d'une page publiée : sous-pages publiées (toute la descendance) et pages publiées qui font un lien vers elle."""
    toutes = toutes if toutes is not None else pages(chemin)
    publiees = {p['route']: p for p in toutes if p['etat'] == 'en_ligne'}
    enfants = {}
    for p in publiees.values():
        enfants.setdefault(p['parent'], []).append(p['route'])
    sous, file = [], list(enfants.get(route, []))
    while file:
        r = file.pop();sous.append(r);file += enfants.get(r, [])
    with cerveau.connecter(chemin or cerveau.BASE) as db:
        departs = {d for (d,) in db.execute('SELECT DISTINCT depart FROM ref_lien WHERE arrivee=?', (route,))}
    liens = sorted(d for d in departs if d in publiees and d != route and d not in sous) + (['*'] if '*' in departs else [])
    return {'sous_pages': len(sous), 'sous_titres': [publiees[r]['titre'] for r in sorted(sous)][:5], 'liens': len([d for d in liens if d != '*']), 'menus': '*' in departs}


def derniere_mise_en_ligne():
    try:
        return json.loads(JOURNAL.read_text())
    except (OSError, ValueError):
        return None


STAGING = 'https://lbt-staging.pages.dev'
DEPOT_SITE = 'Hc-Sky/la-belle-table-site'


def envoyer_staging(plan, executer=subprocess.run):
    """Envoie le contenu dans Supabase (schéma web), puis relance la compilation du staging (CI du site, workflow_dispatch).
    Rien sur le vrai domaine : la CI n'envoie que sur le staging, non indexé."""
    from coordination import supabase_web
    try:
        dsn = supabase_web.adresse('SUPABASE_WEB_ECRITURE_URL')
    except (OSError, KeyError):
        return {'ok': True, 'texte': 'Supabase non configuré : contenu non envoyé.'}
    try:
        resume = supabase_web.pousser(plan, dsn)
    except Exception as e:  # réseau, droits : le contenu publié reste l'ancien (transaction)
        return {'ok': False, 'texte': f'Envoi dans Supabase refusé ({type(e).__name__}) : le staging garde le contenu précédent.'}
    r = executer(['gh', 'workflow', 'run', 'ci-cd.yml', '--ref', 'master', '-R', DEPOT_SITE], capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        return {'ok': False, 'texte': f"Contenu envoyé dans Supabase ({resume['au_lancement']} pages), mais la reconstruction du staging n'a pas pu être lancée."}
    return {'ok': True, 'texte': f"Contenu envoyé dans Supabase ({resume['au_lancement']} pages, {resume['produits']} plateaux) ; "
                                 f"le staging se reconstruit (2 à 3 min) : {STAGING}", 'adresse': STAGING}


def mettre_en_ligne(chemin=None, executer=subprocess.run, envoyer=None):
    """Reconstruit le cerveau, réécrit le plan, construit le site et passe la recette SEO (npm run verifier). Si tout est vert,
    le contenu part dans Supabase et le staging se reconstruit (envoyer_staging) ; le vrai domaine n'est jamais touché.
    Sur une base d'essai (chemin donné), rien ne part sans `envoyer` explicite."""
    from coordination import recherche
    debut = datetime.now(timezone.utc)
    bilan = reconstruire(chemin)
    recherche.construire_fiches(chemin or cerveau.BASE)
    r = executer(['npm', 'run', 'verifier'], cwd=SITE, capture_output=True, text=True, timeout=600,
                 env={**os.environ, 'PATH': f"{SITE / 'node_modules/.bin'}:/opt/homebrew/bin:/usr/local/bin:{os.environ.get('PATH', '')}"})
    sortie = (r.stdout or '') + (r.stderr or '')
    lignes = [l for l in sortie.splitlines() if l.startswith(('Recette', 'À faire', 'Aucune erreur', '- /', '- ')) or 'erreur' in l.lower()][-25:]
    resultat = {'le': debut.isoformat(timespec='seconds'), 'ok': r.returncode == 0, 'pages': bilan['au_lancement'], 'resume': lignes}
    if r.returncode == 0 and (envoyer or chemin is None):
        envoi = (envoyer or (lambda plan: envoyer_staging(plan, executer)))(plan_site.export(chemin))
        resultat['deploiement'] = envoi['texte'];resultat['adresse'] = envoi.get('adresse')
        if envoi['ok'] and envoi.get('adresse'):
            ENVOI.parent.mkdir(parents=True, exist_ok=True)
            ENVOI.write_text(json.dumps({'le': resultat['le'], 'adresse': envoi['adresse']}))
        if not envoi['ok']:
            resultat['ok'] = False;resultat['resume'] = lignes + [envoi['texte']]
    JOURNAL.parent.mkdir(parents=True, exist_ok=True)
    JOURNAL.write_text(json.dumps(resultat, ensure_ascii=False, indent=1))
    return resultat


# ---------------------------------------------------------------------------------------------- Textes à revoir
import re as _re
# Formules devenues fausses avec les décisions du 13 novembre 2026 (pas de boutique, pas de paiement en ligne) : repérées dans
# les textes publiés, jamais corrigées sans l'utilisateur.
ALERTES = [
    (_re.compile(r'command\w*\s+(?:directement\s+)?en\s+ligne|commande\s+en\s+ligne', _re.I), 'parle de commande en ligne : pas de boutique pour l’instant'),
    (_re.compile(r'boutique\s+en\s+ligne|order-catering', _re.I), 'renvoie à une boutique en ligne qui n’existe pas encore'),
    (_re.compile(r'paiement\s+en\s+ligne|payez\s+en\s+ligne', _re.I), 'parle de paiement en ligne'),
]


def alertes(p, contenu):
    """Phrases à revoir dans les balises et les textes d'une page : (champ, extrait, motif)."""
    champs = [('Titre dans Google', 'title', p.get('title')), ('Description dans Google', 'description', p.get('description')), ('H1', 'h1', p.get('h1')),
              ('Chapô', 'chapo', contenu.get('chapo'))]
    champs += [(t.get('titre') or 'Texte', f"texte:{t.get('titre')}", t.get('texte')) for t in contenu.get('textes', [])]
    champs += [('Question fréquente', 'faq', f"{q.get('question', '')} {q.get('reponse', '')}") for q in contenu.get('faq', [])]
    vues = []
    for champ, cle, texte in champs:
        for motif, raison in ALERTES:
            for m in motif.finditer(texte or ''):
                brut = _phrase_autour(texte, m.start(), m.end(), lisible=False)  # telle qu'écrite (liens Markdown compris)
                phrase_entiere = _phrase_autour(texte, m.start(), m.end())
                proposition = corriger(phrase_entiere)
                vues.append({'champ': champ, 'cle': cle, 'phrase': m.group(0), 'extrait': phrase_entiere, 'raison': raison,
                             'proposition': proposition if proposition != phrase_entiere else '',
                             'brut': brut, 'brut_corrige': corriger(brut)})  # l'éditeur remplace l'une par l'autre (« Appliquer »)
    return vues


def _phrase_autour(texte, debut, fin, lisible=True):
    """La phrase entière qui contient [debut, fin] ; lisible : liens Markdown ramenés à leur texte, pour la lire et la comparer."""
    d = max(texte.rfind(c, 0, debut) for c in '.?!\n') + 1
    f = min([i for i in (texte.find(c, fin) for c in '.?!\n') if i >= 0] or [len(texte)])
    phrase = texte[d:f + 1 if f < len(texte) and texte[f] in '.?!' else f].strip()
    if not lisible:
        return phrase
    return _re.sub(r'\[([^\]]+)\]\([^)]*\)', r'\1', phrase).replace('**', '')


# ---------------------------------------------------------------------------------------------- Créer une page
import unicodedata as _ud
# Bloc de la page parente qui liste ses sous-pages, selon son gabarit (src/data/gabarits.ts du site).
BLOC_ENFANTS = {'PillarPage': 'Bloc « Par occasion / par besoin » (liste de liens)', 'CategoryPage': 'Bloc « Trouvez le bon format » (liste de liens)',
                'CityPage': 'Bloc « Services dans cette ville »', 'ContentPage': 'Bloc « Pages liées » ↓ format précis'}


def adresse(titre):
    """« Idées d'apéro pour 10 » → « idees-d-apero-pour-10 »."""
    t = _ud.normalize('NFKD', _re.sub(r"[’'‘`]", ' ', titre)).encode('ascii', 'ignore').decode().lower()
    return _re.sub(r'[^a-z0-9]+', '-', t).strip('-')[:70].strip('-')


def parents_possibles(chemin=None):
    """Rubriques où ranger une nouvelle page : piliers, catégories, villes et pages publiées."""
    ordre = [p for _nom, liste in vue(chemin)['groupes'] for p in liste]  # ordre de navigation, comme la liste
    return [p for p in ordre if p['etat'] == 'en_ligne' and p['gabarit'] in BLOC_ENFANTS]


def creer_page(genre, titre, parent=None, mot_cle=None, chemin=None):
    """Nouvelle page (rangée dans une rubrique) ou nouvel article de guide, non publiée : on l'écrit, puis on la publie.
    Décisions « page_ajoutee » puis « creation » (liens de structure), « publication » plus_tard. Rend sa route."""
    base = chemin or cerveau.BASE
    titre = ' '.join((titre or '').split())
    if len(titre) < 3:
        raise ValueError('Donnez un titre d’au moins trois caractères.')
    slug = adresse(titre)
    with cerveau.connecter(base) as db:
        if genre == 'article':
            route, gab, typ, silo, porte = f'/guides/{slug}/', 'GuidePage', 'guide', None, 'À terre'
            parent = '/'
            guides = [r for (r,) in db.execute("SELECT route FROM ref_page WHERE gabarit='GuidePage' AND statut='a_construire' AND coalesce(publication,'lancement')='lancement' ORDER BY route")][:3]
            liens = [{'depart': '*', 'arrivee': route, 'ancre': titre, 'emplacement': 'Pied de page › conseils'}]
            liens += [{'depart': route, 'arrivee': g, 'ancre': None, 'emplacement': 'Bloc « Autres guides »'} for g in guides]
        else:
            ligne = db.execute("SELECT route, gabarit, silo, porte FROM ref_page WHERE route=? AND statut='a_construire'", (referentiel.route(parent or ''),)).fetchone()
            if not ligne or ligne['gabarit'] not in BLOC_ENFANTS:
                raise ValueError('Choisissez la rubrique où ranger la page.')
            parent = ligne['route'];route, gab, typ, silo, porte = f'{parent}{slug}/', 'ContentPage', 'page', ligne['silo'], ligne['porte']
            liens = [{'depart': parent, 'arrivee': route, 'ancre': titre, 'emplacement': BLOC_ENFANTS[ligne['gabarit']]},
                     {'depart': route, 'arrivee': parent, 'ancre': None, 'emplacement': 'Fil d’Ariane + bloc « Pages liées » ↑'},
                     {'depart': route, 'arrivee': '/devis/', 'ancre': 'Demander un devis', 'emplacement': 'CTA de fin'}]
        if db.execute('SELECT 1 FROM ref_page WHERE route=?', (route,)).fetchone():
            raise ValueError(f'L’adresse {route} existe déjà : changez le titre.')
        titres = dict(db.execute('SELECT route, titre FROM ref_page').fetchall())
    for l in liens:  # ancre = titre de la page cible (règle du site)
        l['ancre'] = l['ancre'] or titres.get(l['arrivee'])
    note = _note('Créée')
    referentiel.decider('page_ajoutee', route, {'titre': titre, 'parent': parent, 'silo': silo, 'gabarit': gab, 'type': typ, 'mot_cle': (mot_cle or '').strip() or None,
                                               'porte': porte, 'phase': 'Phase 1', 'bouton': 'Demander un devis', 'niveau': 'Page'}, note, base)
    referentiel.decider('creation', route, {'gabarit': gab, 'type': typ, 'liens': liens}, note, base)
    referentiel.decider('h1', route, titre, note, base)
    referentiel.decider('publication', route, 'plus_tard', note, base)
    reconstruire(chemin)
    return route


# ---------------------------------------------------------------------------------------------- Photo d'un plateau
DONNEES_LBT = Path.home() / 'Documents/LBT-donnees'
RELIEF = Path(__file__).resolve().parents[1] / '.runtime/site/relief'
EXTENSIONS_PHOTO = {'.png': 'PNG', '.jpg': 'JPEG', '.jpeg': 'JPEG', '.webp': 'WEBP'}


def etat_relief(pid):
    try:
        return json.loads((RELIEF / f'{pid}.json').read_text())
    except (OSError, ValueError):
        return None


def dimensions(octets):
    """Largeur et hauteur d'une image PNG, JPEG ou WebP, lues dans son en-tête (sans dépendance) ; None si illisible."""
    import struct
    try:
        if octets[:8] == b'\x89PNG\r\n\x1a\n' and octets[12:16] == b'IHDR':
            return struct.unpack('>II', octets[16:24])
        if octets[:2] == b'\xff\xd8':
            i = 2
            while i < len(octets) - 9:
                if octets[i] != 0xFF:
                    i += 1;continue
                marque = octets[i + 1]
                if marque in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                    h, l = struct.unpack('>HH', octets[i + 5:i + 9]);return l, h
                if marque in (0xD8, 0x01) or 0xD0 <= marque <= 0xD7:
                    i += 2;continue
                i += 2 + struct.unpack('>H', octets[i + 2:i + 4])[0]
        if octets[:4] == b'RIFF' and octets[8:12] == b'WEBP':
            bloc = octets[12:16]
            if bloc == b'VP8 ':
                l, h = struct.unpack('<HH', octets[26:30]);return l & 0x3FFF, h & 0x3FFF
            if bloc == b'VP8L':
                b = octets[21:25];return 1 + (((b[1] & 0x3F) << 8) | b[0]), 1 + (((b[3] & 0xF) << 10) | (b[2] << 2) | ((b[1] & 0xC0) >> 6))
            if bloc == b'VP8X':
                return 1 + int.from_bytes(octets[24:27], 'little'), 1 + int.from_bytes(octets[27:30], 'little')
    except (IndexError, struct.error):
        return None
    return None


def changer_photo(pid, nom_fichier, contenu, chemin=None, lancer=True):
    """Nouvelle photo d'un plateau : rangée avec les données de La Belle Table, décision « photo_produit », puis le relief 3D
    est recalculé en arrière-plan (analyse, découpe, étages, publication dans le site). Le site garde l'ancienne d'ici là."""
    ext = Path(nom_fichier or '').suffix.lower()
    if ext not in EXTENSIONS_PHOTO:
        raise ValueError('Format accepté : PNG, JPEG ou WebP.')
    if not 20_000 < len(contenu) < 40_000_000:
        raise ValueError('Image trop petite ou trop lourde (40 Mo au plus).')
    taille = dimensions(contenu)
    if not taille:
        raise ValueError('Ce fichier n’est pas une image lisible.')
    largeur, hauteur = taille
    if min(largeur, hauteur) < 800:
        raise ValueError(f'Photo trop petite ({largeur} × {hauteur} px) : 800 px au moins de côté, vue du dessus.')
    if pid not in {p['id'] for p in produits(chemin)}:
        raise ValueError('Plateau inconnu.')
    relatif = f'catalogue/photos/{pid}-{datetime.now().strftime("%Y%m%d-%H%M%S")}{ext}'
    cible = DONNEES_LBT / relatif;cible.parent.mkdir(parents=True, exist_ok=True);cible.write_bytes(contenu)
    referentiel.decider('photo_produit', pid, {'photo': relatif}, _note('Photo changée'), chemin or cerveau.BASE)
    reconstruire(chemin)
    if lancer:
        threading.Thread(target=calculer_relief, args=(pid, cible), daemon=True).start()
    return relatif


def calculer_relief(pid, photo, executer=subprocess.run):
    """Chaîne du site (scripts/plateaux-3d) pour un plateau, dans l'environnement Python du site (.outils/venv)."""
    RELIEF.mkdir(parents=True, exist_ok=True)
    etat = RELIEF / f'{pid}.json'
    py = str(SITE / '.outils/venv/bin/python');s3d = SITE / 'scripts/plateaux-3d'
    cache, decoupe, relief = SITE / '.outils/cache' / pid, SITE / '.outils/decoupe' / pid, SITE / '.outils/relief' / pid
    groupes = s3d / 'groupes' / f'{pid}.json'
    etapes = [('Analyse de la photo', [py, str(s3d / 'analyser.py'), str(photo), str(cache)]),
              ('Découpe', [py, str(s3d / 'decouper.py'), str(photo), str(cache), str(decoupe)]),
              ('Étages du relief', [py, str(s3d / 'calques.py'), str(decoupe), str(relief)] + ([str(groupes)] if groupes.is_file() else [])),
              ('Publication dans le site', [py, str(s3d / 'publier.py')])]
    debut = datetime.now(timezone.utc).isoformat(timespec='seconds')
    for i, (nom, cmd) in enumerate(etapes):
        etat.write_text(json.dumps({'statut': 'en_cours', 'etape': nom, 'n': i + 1, 'sur': len(etapes), 'debut': debut}, ensure_ascii=False))
        if cmd[1].endswith('analyser.py') and cache.exists():
            import shutil
            shutil.rmtree(cache)  # nouvelle photo : l'analyse en cache ne vaut plus
        r = executer(cmd, cwd=SITE, capture_output=True, text=True, timeout=1800)
        if r.returncode != 0:
            etat.write_text(json.dumps({'statut': 'echec', 'etape': nom, 'erreur': ((r.stderr or r.stdout or '')[-400:]).strip(), 'debut': debut}, ensure_ascii=False))
            return False
    etat.write_text(json.dumps({'statut': 'fait', 'fin': datetime.now(timezone.utc).isoformat(timespec='seconds'), 'debut': debut}, ensure_ascii=False))
    return True


# ---------------------------------------------------------------------------------------------- Corrections proposées
import difflib as _difflib
import html as _html
CORRECTIONS = Path(__file__).resolve().parents[1] / '.runtime/site/corrections.json'
# Réécritures de « commande en ligne ». 17 novembre 2026 : pas de boutique, tout passe par la demande de devis.
# D'abord les phrases réécrites à la main (corrections_devis.json) ; puis, pour une phrase nouvelle, des règles simples,
# la plus précise d'abord. Une phrase qui garde une formule fautive reste « à reprendre à la main ».
PHRASES_DEVIS = json.loads((Path(__file__).with_name('corrections_devis.json')).read_text())['phrases']
REECRITURES = [
    (_re.compile(r'(:\s*)commande en ligne(\s*\|)', _re.I), r'\1livraison et devis\2'),  # title : « Traiteur Antibes : commande en ligne | … »
    (_re.compile(r'commande en ligne ou par devis', _re.I), 'commande sur devis'),
    (_re.compile(r'(commande) (?:est accessible )?en ligne', _re.I), r'\1 sur devis'),
    (_re.compile(r'\bCommandez (?:directement )?en ligne'), 'Demandez un devis'),
    (_re.compile(r'\bcommandez (?:directement )?en ligne', _re.I), 'demandez un devis'),
    (_re.compile(r'\bcommander (?:directement )?en ligne', _re.I), 'demander un devis'),
]


def corriger(texte):
    for avant, apres in PHRASES_DEVIS.items():
        texte = texte.replace(avant, apres)
    for motif, remplacement in REECRITURES:
        texte = motif.sub(remplacement, texte)
    return texte


def _champs_page(p):
    """Les champs modifiables d'une page, sous une clé stable : balises, chapô, chaque texte, questions."""
    champs = [('title', 'Titre dans Google', p.get('title') or ''), ('description', 'Description dans Google', p.get('description') or ''),
              ('h1', 'Titre de la page (H1)', p.get('h1') or ''), ('chapo', 'Chapô', p.get('chapo') or '')]
    champs += [(f"texte:{t['titre']}", t['titre'], t['texte']) for t in p.get('textes', [])]
    champs += [('faq', 'Questions fréquentes', p.get('faq') or '')]
    return champs


_MOT = _re.compile(r"[\w’'-]+|[^\w\s]|\s+")


def _operations(avant, apres):
    """Différences mot à mot (la ponctuation à part) ; deux changements séparés d'un simple espace n'en font qu'un."""
    a, b = _MOT.findall(avant), _MOT.findall(apres)
    ops = []
    for op in _difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if ops and op[0] != 'equal' and len(ops) >= 2 and ops[-1][0] == 'equal' and ''.join(a[ops[-1][1]:ops[-1][2]]).isspace() and ops[-2][0] != 'equal':
            espace = ops.pop();prec = ops.pop()
            ops.append(('replace', prec[1], op[2], prec[3], op[4]))
        elif ops and op[0] != 'equal' and ops[-1][0] != 'equal':
            prec = ops.pop();ops.append(('replace', prec[1], op[2], prec[3], op[4]))
        else:
            ops.append(op)
    return a, b, ops


def ecart(avant, apres):
    """Avant et après en HTML, mot à mot : retraits barrés d'un côté, ajouts surlignés de l'autre ; le reste abrégé."""
    a, b, ops = _operations(avant, apres)
    gauche, droite = [], []
    for op, i1, i2, j1, j2 in ops:
        x, y = _html.escape(''.join(a[i1:i2])), _html.escape(''.join(b[j1:j2]))
        if op == 'equal':
            court = x if len(x) <= 160 else x[:x.rfind(' ', 0, 80) + 1 or 80].rstrip() + ' … ' + x[x.find(' ', len(x) - 80) + 1 or -80:].lstrip()  # coupé entre deux mots
            gauche.append(court);droite.append(court)
        else:
            if x:
                gauche.append(f'<del>{x}</del>')
            if y:
                droite.append(f'<ins>{y}</ins>')
    fusion = lambda h, b: _re.sub(rf'</{b}>(\s+)<{b}>', r'\1', h)  # « <del>en</del> <del>ligne</del> » → « <del>en ligne</del> »
    return fusion(''.join(gauche), 'del'), fusion(''.join(droite), 'ins')


def preparer_corrections(chemin=None):
    """Une proposition par page publiée à revoir : champs changés (avant, après), et ce qui reste à reprendre à la main."""
    props = []
    for x in pages(chemin):
        if x['etat'] != 'en_ligne' or not x['alertes']:
            continue
        p = page(x['route'], chemin);changes, restes = [], []
        for cle, nom, avant in _champs_page(p):
            apres = corriger(avant)
            if apres != avant:
                changes.append({'cle': cle, 'nom': nom, 'avant': avant, 'apres': apres})
            if any(m.search(apres) for m, _r in ALERTES):
                restes.append(nom)
        if changes or restes:
            props.append({'route': p['route'], 'titre': p['titre'], 'type': TYPES.get(p['gabarit'], p['gabarit']), 'champs': changes, 'a_la_main': restes})
    CORRECTIONS.parent.mkdir(parents=True, exist_ok=True)
    CORRECTIONS.write_text(json.dumps({'le': datetime.now(timezone.utc).isoformat(timespec='seconds'), 'pages': props}, ensure_ascii=False, indent=1))
    return props


def corrections():
    try:
        d = json.loads(CORRECTIONS.read_text())
    except (OSError, ValueError):
        return None
    for prop in d['pages']:
        for c in prop['champs']:
            c['gauche'], c['droite'] = ecart(c['avant'], c['apres'])
    return d


def valider_corrections(routes, chemin=None):
    """Applique les propositions des pages cochées (décisions comme une modification dans l'éditeur), une seule
    reconstruction à la fin. Une page modifiée entre-temps n'est pas écrasée : sa proposition est ignorée."""
    d = corrections() or {'pages': []};faites, ignorees = [], []
    choisies = set(routes);restantes = []
    for prop in d['pages']:
        if prop['route'] not in choisies:
            restantes.append(prop);continue
        p = page(prop['route'], chemin);actuel = {cle: v for cle, _n, v in _champs_page(p)}
        if any(actuel.get(c['cle']) != c['avant'] for c in prop['champs']):
            ignorees.append(prop['route']);continue
        nouveau = {**actuel, **{c['cle']: c['apres'] for c in prop['champs']}}
        champs = {k: nouveau[k] for k in ('title', 'description', 'h1', 'chapo', 'faq')}
        champs['titre'] = p['titre'];champs['bloc'] = [t['titre'] for t in p['textes']];champs['texte'] = [nouveau[f"texte:{t['titre']}"] for t in p['textes']]
        enregistrer_page(prop['route'], champs, chemin, reconstruire_apres=False)
        faites.append(prop['route'])
        if prop['a_la_main']:
            restantes.append({**prop, 'champs': []})
    if faites:
        reconstruire(chemin)
    for prop in restantes:
        for c in prop['champs']:
            c.pop('gauche', None);c.pop('droite', None)
    CORRECTIONS.write_text(json.dumps({**{k: v for k, v in d.items() if k != 'pages'}, 'pages': restantes}, ensure_ascii=False, indent=1))
    return faites, ignorees



def plan_corrige(plan, props):
    """Le plan du site avec les corrections proposées appliquées (balises et contenu des pages concernées)."""
    from coordination import contenus_seo
    pages_plan = {p['route']: p for p in plan['pages']}
    for prop in props:
        p = pages_plan.get(prop['route'])
        if not p:
            continue
        contenu = dict(p.get('contenu') or {})
        for c in prop['champs']:
            if c['cle'] in ('title', 'description', 'h1'):
                p[c['cle']] = c['apres']
            elif c['cle'] == 'chapo':
                contenu['chapo'] = c['apres']
            elif c['cle'] == 'faq':
                contenu['faq'] = contenus_seo.lire_faq(c['apres'])
            elif c['cle'].startswith('texte:'):
                titre = c['cle'][6:]
                contenu['textes'] = [({**t, 'texte': c['apres']} if t.get('titre') == titre else t) for t in contenu.get('textes', [])]
        p['contenu'] = contenu
    return plan


def apercu_corrections():
    """Les deux aperçus à comparer : le site actuel et le site avec toutes les corrections proposées. Rend leurs clés."""
    from coordination import apercu_site
    d = corrections()
    if not d or not d['pages']:
        raise ValueError('Aucune correction en attente.')
    avant = plan_site.export()
    apres = plan_corrige(json.loads(json.dumps(avant)), d['pages'])
    return apercu_site.cle_plan('avant', avant), apercu_site.cle_plan('apres', apres)


def segments(prop):
    """Passages retirés et ajoutés d'une proposition, chacun avec les mots qui l'entourent (« contexte ») pour ne le repérer
    qu'à sa place dans la page ; texte brut, sans Markdown. Un retrait sans ajout laisse un repère autour de sa place."""
    retires, ajoutes, reperes = [], [], []
    nettoyer = lambda t: ' '.join(_re.sub(r'\[([^\]]+)\]\([^)]*\)', r'\1', t).replace('**', '').split())
    def autour(mots, i, j, n=8):
        return nettoyer(''.join(mots[max(0, i - n):j + n])), nettoyer(''.join(mots[i:j]))
    for c in prop['champs']:
        a, b, ops = _operations(c['avant'], c['apres'])
        for op, i1, i2, j1, j2 in ops:
            if op in ('delete', 'replace'):
                ctx, t = autour(a, i1, i2)
                if t.strip(' ,.;:') and t in ctx:
                    retires.append({'c': ctx, 't': t})
            if op in ('insert', 'replace'):
                ctx, t = autour(b, j1, j2)
                if t.strip(' ,.;:') and t in ctx:
                    ajoutes.append({'c': ctx, 't': t})
            elif op == 'delete':
                ctx, _t = autour(b, j1, j1)
                if len(ctx) > 6:
                    reperes.append({'c': ctx, 't': ctx})
    return {'retires': retires, 'ajoutes': ajoutes, 'reperes': reperes}



FIN_PHRASE = _re.compile(r'[.?!]|\s*\n\s*')
VISIBLES_GOOGLE = {'title', 'description'}


def changements(prop):
    """Chaque changement d'une page, lisible : où (champ, intertitre ou question), la phrase avant et après (HTML, retrait
    barré, ajout surligné) et de quoi le retrouver dans les deux aperçus (contexte du retrait, de l'ajout ou de la place)."""
    nettoyer = lambda t: ' '.join(_re.sub(r'\[([^\]]+)\]\([^)]*\)', r'\1', t).replace('**', '').replace('## ', '').split())
    liste = []
    for c in prop['champs']:
        a, b, ops = _operations(c['avant'], c['apres'])
        for op, i1, i2, j1, j2 in ops:
            if op == 'equal':
                continue
            def phrase(mots, i, j):  # de la fin de la phrase précédente à la fin de celle-ci
                d = i
                while d > 0 and not FIN_PHRASE.fullmatch(mots[d - 1]):
                    d -= 1
                f = j
                while f < len(mots) and not FIN_PHRASE.fullmatch(mots[f]):
                    f += 1
                return d, min(len(mots), f + 1)
            da, fa = phrase(a, i1, i2);db, fb = phrase(b, j1, j2)
            debut_ligne = _re.compile(r'^(?:##\s*|[QR]\s*:\s*|-\s+)')
            pa, pb = debut_ligne.sub('', ''.join(a[da:fa]).strip()), debut_ligne.sub('', ''.join(b[db:fb]).strip())
            gauche, droite = ecart(pa, pb)
            # Où : le champ, précisé par l'intertitre (texte) ou la question (FAQ) qui précède le changement.
            ou = c['nom']
            avant_texte = ''.join(a[:i1])
            if c['cle'].startswith('texte:'):
                inter = _re.findall(r'^##\s*(.+)$', avant_texte, _re.M)
                ou = f"Texte « {c['nom']} »" + (f" › {inter[-1].strip()}" if inter else '')
            elif c['cle'] == 'faq':
                q = _re.findall(r'^Q\s*:\s*(.+)$', avant_texte, _re.M)
                ou = 'Question fréquente' + (f" « {q[-1].strip()} »" if q else '')
            ctx = lambda mots, i, j, n=8: nettoyer(''.join(mots[max(0, i - n):j + n]))
            t_a, t_b = nettoyer(''.join(a[i1:i2])), nettoyer(''.join(b[j1:j2]))
            liste.append({'id': len(liste), 'ou': ou, 'google': c['cle'] in VISIBLES_GOOGLE, 'gauche': gauche, 'droite': droite,
                          'retire': {'c': ctx(a, i1, i2), 't': t_a} if t_a.strip(' ,.;:') else None,
                          'ajout': {'c': ctx(b, j1, j2), 't': t_b} if t_b.strip(' ,.;:') else None,
                          'repere': {'c': ctx(b, j1, j1), 't': ctx(b, j1, j1)} if not t_b.strip(' ,.;:') else None})
    return liste
