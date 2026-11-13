"""Outils SEO nommés : des requêtes fixes sur le référentiel, que l'agent appelle avec des paramètres.

Le serveur calcule, le modèle rédige : chaque résultat porte sa provenance, et aucun nombre ne doit venir d'ailleurs.
Le graphe des liens se calcule ici, sans dépendance (parcours en largeur, PageRank simple).
"""
from collections import defaultdict, deque
import difflib
import json

from coordination import cerveau
from coordination.referentiel import cle, route as normaliser_route

EXTERNE = 'externe'


def _db(chemin=None):
    return cerveau.connecter(chemin or cerveau.BASE)


def _lignes(db, requete, *parametres):
    return [dict(r) for r in db.execute(requete, parametres).fetchall()]


def trouver_page(texte, chemin=None):
    """Retrouve une page par route exacte, sinon par titre, H1 ou mot-clé approchant. Rend les meilleures correspondances."""
    with _db(chemin) as db:
        exacte = _lignes(db, 'SELECT route, titre, statut FROM ref_page WHERE route=?', normaliser_route(texte))
        if exacte:
            return exacte
        pages = _lignes(db, 'SELECT route, titre, mot_cle, h1, statut FROM ref_page')
    cible = cle(texte)
    notes = []
    for p in pages:
        candidats = [cle(p.get(c) or '') for c in ('titre', 'mot_cle', 'h1')] + [cle(p['route'].replace('/', ' ').replace('-', ' '))]
        notes.append((max(difflib.SequenceMatcher(None, cible, x).ratio() for x in candidats if x), p))
    return [dict(p, score=round(n, 2)) for n, p in sorted(notes, key=lambda x: -x[0])[:5] if n >= 0.5]


def plan_page(route, chemin=None):
    """Tout ce qu'il faut pour travailler une page : fiche, mots-clés placés, liens, gabarit, règles, audit de l'existant."""
    r = normaliser_route(route)
    with _db(chemin) as db:
        page = db.execute('SELECT * FROM ref_page WHERE route=?', (r,)).fetchone()
        if not page:
            return {'erreur': 'page inconnue', 'suggestions': trouver_page(route, chemin)}
        page = dict(page)
        mots = _lignes(db, '''SELECT p.emplacement, m.texte, m.volume, m.kd, m.intention, p.page_propre, p.statut, p.motif, p.source, p.provenance
                              FROM ref_placement p JOIN ref_mot_cle m ON m.cle=p.cle WHERE p.route=? ORDER BY (p.emplacement LIKE 'principal%') DESC, m.volume DESC''', r)
        sortants = _lignes(db, "SELECT arrivee, ancre, emplacement, portee, source FROM ref_lien WHERE depart=? ORDER BY rowid", r)
        entrants = _lignes(db, "SELECT depart, ancre, emplacement, portee, source FROM ref_lien WHERE arrivee=? AND depart!='*' ORDER BY rowid", r)
        enfants = _lignes(db, 'SELECT route, titre, type, statut, mot_cle, volume FROM ref_page WHERE parent=? ORDER BY volume DESC', r)
        gabarit = db.execute('SELECT * FROM ref_gabarit WHERE nom=?', (page.get('gabarit') or '',)).fetchone()
        regles = _lignes(db, 'SELECT section, texte FROM ref_regle ORDER BY id')
        audit = _lignes(db, 'SELECT url, titre, statut_http, description FROM ref_audit_page WHERE route=?', r)
    # L'essentiel d'abord ; les liens du menu et du pied de page (des centaines, tous identiques) sont regroupés,
    # ceux du contenu restent en entier : un résultat coupé ne perd ainsi ni les enfants ni le gabarit.
    entrants_contenu, entrants_globaux = _separer_liens(entrants)
    sortants_contenu, sortants_globaux = _separer_liens(sortants)
    return {'page': page, 'mots_cles': mots, 'enfants': enfants, 'gabarit': dict(gabarit) if gabarit else None, 'site_actuel': audit,
            'nombre_liens_sortants': len(sortants), 'nombre_liens_entrants': len(entrants),
            'liens_sortants': sortants_contenu, 'liens_sortants_globaux': sortants_globaux,
            'liens_entrants': entrants_contenu, 'liens_entrants_globaux': entrants_globaux, 'regles': regles}


def _separer_liens(liens):
    """Liens de contenu en entier ; liens globaux (menu, pied de page) comptés par emplacement et ancre."""
    contenu, globaux = [], defaultdict(int)
    for l in liens:
        portee = l.pop('portee', None)
        if portee == 'global':
            globaux[(l.get('emplacement'), l.get('ancre'))] += 1
        else:
            contenu.append(l)
    return contenu, [{'emplacement': e, 'ancre': a, 'nombre': n} for (e, a), n in sorted(globaux.items(), key=lambda x: -x[1])]


def _meme(valeur, attendu):
    """Filtre tolérant : majuscules, accents et « À » initial ignorés (« terre » = « À terre », « pilier » = « Pilier »)."""
    v, a = cle(valeur), cle(attendu)
    return v == a or v.removeprefix('a ') == a


def pages(silo=None, statut=None, phase=None, type_page=None, niveau=None, porte=None, chemin=None):
    """Liste filtrée des pages ; chaque filtre est facultatif et tolère majuscules, accents et « À » initial."""
    filtres = [(colonne, valeur) for colonne, valeur in [('silo', silo), ('statut', statut), ('phase', phase), ('type', type_page), ('niveau', niveau), ('porte', porte)] if valeur]
    with _db(chemin) as db:
        lignes = _lignes(db, 'SELECT route, titre, type, gabarit, silo, statut, optionnelle, mot_cle, volume, kd, phase, porte, niveau FROM ref_page ORDER BY silo, volume DESC')
    return [l for l in lignes if all(_meme(l[colonne], valeur) for colonne, valeur in filtres)]


def silos(chemin=None):
    with _db(chemin) as db:
        return _lignes(db, '''SELECT s.id, s.nom, s.pilier, s.statut, count(p.route) AS pages, sum(p.optionnelle) AS optionnelles,
                              sum(p.phase='Phase 1') AS phase_1, sum(p.phase='Phase 2') AS phase_2, sum(p.route IS NOT NULL AND p.phase IS NULL) AS sans_phase
                              FROM ref_silo s LEFT JOIN ref_page p ON p.silo=s.id GROUP BY s.id ORDER BY pages DESC''')


def decisions_mots_cles(chemin=None):
    """Décisions notées dans le classeur (onglet « Haut de gamme ») : mot-clé, volume, KD, décision et source."""
    with _db(chemin) as db:
        return _lignes(db, "SELECT texte, volume, kd, substr(detail, 12) AS decision, provenance FROM ref_mesure WHERE detail LIKE 'décision :%' ORDER BY volume DESC")


def mot_cle(texte, chemin=None):
    """Fiche d'un mot-clé : valeur retenue, toutes les mesures par source, écarts, pages qui l'accueillent, concurrents positionnés."""
    k = cle(texte)
    with _db(chemin) as db:
        fiche = db.execute('SELECT * FROM ref_mot_cle WHERE cle=?', (k,)).fetchone()
        if not fiche:
            proches = [r[0] for r in db.execute("SELECT texte FROM ref_mot_cle WHERE cle LIKE ? ORDER BY volume DESC LIMIT 8", ('%' + k + '%',))]
            return {'erreur': 'mot-clé inconnu', 'proches': proches}
        return {'fiche': dict(fiche), 'mesures': _lignes(db, 'SELECT source, volume, kd, cpc, intention, date, detail, provenance FROM ref_mesure WHERE cle=?', k),
                'ecarts': _lignes(db, 'SELECT champ, retenu, valeurs FROM ref_conflit WHERE cle=?', k),
                'pages': _lignes(db, 'SELECT route, emplacement, page_propre FROM ref_placement WHERE cle=?', k),
                'concurrents': _lignes(db, 'SELECT domaine, position, url FROM ref_position WHERE cle=? ORDER BY position', k)}


def _forme(c):
    """Clé de rapprochement singulier/pluriel : « plateaux repas » et « plateau repas » visent la même page."""
    return ' '.join(m[:-1] if len(m) > 3 and m[-1] in 'sx' else m for m in c.split())


def _couverts(db):
    """Formes des mots-clés qui ont déjà une page (placement actif ou remplacé)."""
    return {_forme(r[0]) for r in db.execute('SELECT DISTINCT cle FROM ref_placement')}


def mots_cles(volume_min=0, kd_max=None, intention=None, pertinence=None, sans_page=False, limite=25, chemin=None):
    """Mots-clés filtrés par volume, KD maximal et intention, placés ou non (colonne a_une_page).
    pertinence : place, pertinent ou hors_sujet ; par défaut tout sauf le hors sujet probable."""
    conditions, valeurs = ['coalesce(volume,0) >= ?'], [volume_min]
    if pertinence:
        conditions.append('pertinence=?');valeurs.append(pertinence)
    else:
        conditions.append("pertinence != 'hors_sujet'")
    if kd_max is not None:
        conditions.append('kd <= ?');valeurs.append(kd_max)
    if intention:
        conditions.append('intention LIKE ?');valeurs.append('%' + intention + '%')
    with _db(chemin) as db:
        couverts = _couverts(db)
        lignes = _lignes(db, 'SELECT cle, texte, volume, kd, intention, pertinence, motif FROM ref_mot_cle WHERE ' + ' AND '.join(conditions) + ' ORDER BY volume DESC', *valeurs)
    sortie = []
    for l in lignes:
        l['a_une_page'] = _forme(l.pop('cle')) in couverts
        if not (sans_page and l['a_une_page']):
            sortie.append(l)
    return sortie[:limite]


def mots_cles_sans_page(volume_min=0, kd_max=None, intention=None, pertinence='pertinent', limite=20, chemin=None):
    """Mots-clés sans aucune page dans l'architecture, filtrés ; par défaut les seuls pertinents (le bruit Semrush est écarté)."""
    sortie = mots_cles(volume_min, kd_max, intention, pertinence, sans_page=True, limite=limite, chemin=chemin)
    for l in sortie:
        l.pop('a_une_page', None)
    return sortie


def cannibalisation(chemin=None):
    """Mots-clés encore visés par plusieurs pages. Les placements remplacés par une page dédiée (décision du 4 novembre) sont comptés à part."""
    with _db(chemin) as db:
        restantes = _lignes(db, '''SELECT m.texte, m.volume, group_concat(p.route || ' (' || p.emplacement || ')', ' ; ') AS pages, count(DISTINCT p.route) AS nb
                                   FROM ref_placement p JOIN ref_mot_cle m ON m.cle=p.cle WHERE p.statut='actif' GROUP BY p.cle HAVING count(DISTINCT p.route) > 1 ORDER BY m.volume DESC''')
        resolues = db.execute("SELECT count(*) FROM ref_placement WHERE statut='remplace'").fetchone()[0]
    return {'a_arbitrer': restantes, 'resolues_par_page_dediee': resolues}


def concurrents(chemin=None):
    with _db(chemin) as db:
        return _lignes(db, 'SELECT domaine, type, mots_cles, trafic, autorite, date FROM ref_concurrent ORDER BY trafic DESC')


def concurrent_sans_page(domaine=None, volume_min=0, inclure_hors_sujet=False, limite=30, chemin=None):
    """Mots-clés où un concurrent est positionné et où nous n'avons aucune page ; marques et villes hors zone écartées par défaut."""
    from coordination.referentiel import pertinence
    conditions = ['coalesce(p.volume,0) >= ?'];valeurs = [volume_min]
    if domaine:
        conditions.append('p.domaine=?');valeurs.append(domaine)
    with _db(chemin) as db:
        couverts = _couverts(db)
        lignes = _lignes(db, '''SELECT p.domaine, p.cle, p.texte, p.position, p.volume, p.url FROM ref_position p
                                WHERE ''' + ' AND '.join(conditions) + ' ORDER BY p.volume DESC', *valeurs)
    sortie = []
    for l in lignes:
        k = l.pop('cle')
        if _forme(k) in couverts:
            continue
        l['pertinence'], l['motif'] = pertinence(k, False)
        if inclure_hors_sujet or l['pertinence'] != 'hors_sujet':
            sortie.append(l)
    return sortie[:limite]


def pages_concurrentes(domaine, limite=20, chemin=None):
    with _db(chemin) as db:
        return _lignes(db, 'SELECT url, mots_cles, trafic, part FROM ref_page_concurrente WHERE domaine=? ORDER BY trafic DESC LIMIT ?', domaine, limite)


def audit_site(chemin=None):
    """Le site actuel : chaque URL auditée, ses problèmes, et si elle existe dans le nouveau plan."""
    with _db(chemin) as db:
        plan = {r for (r,) in db.execute('SELECT route FROM ref_page')}
        pages_audit = _lignes(db, 'SELECT url, route, titre, statut_http, profondeur, liens_entrants, liens_sortants FROM ref_audit_page')
        problemes = defaultdict(list)
        for p in db.execute('SELECT url, probleme, valeur FROM ref_audit_probleme'):
            problemes[p['url']].append(f"{p['probleme']} ({p['valeur']})")
    for p in pages_audit:
        p['problemes'] = problemes.get(p['url'], [])
        p['dans_le_plan'] = p['route'] in plan
    return pages_audit


def redirections_a_prevoir(chemin=None):
    """Pages actuelles en 200 absentes du nouveau plan : chacune demandera une redirection 301 décidée par un humain.
    Fichiers techniques (robots.txt, sitemap.xml, llms.txt) exclus ; variantes www et .html regroupées."""
    groupes = {}
    for p in audit_site(chemin):
        if p['dans_le_plan'] or str(p['statut_http']) != '200' or p['route'].rstrip('/').endswith(('.txt', '.xml')):
            continue
        cle_route = p['route'].replace('.html', '').rstrip('/') + '/'
        groupes.setdefault(cle_route, {'route_actuelle': cle_route, 'variantes': [], 'titre': p['titre'], 'vue_par': ['audit'], 'impressions': 0})['variantes'].append(p['url'])
    with _db(chemin) as db:
        decidees = {r['ancienne']: (r['nouvelle'], r['decide_le']) for r in db.execute('SELECT * FROM ref_redirection')}
        plan = {r for (r,) in db.execute('SELECT route FROM ref_page')}
        # Search Console voit des pages que l'audit n'a pas parcourues (version anglaise, FAQ…) : elles aussi devront être redirigées.
        vues = db.execute('SELECT route, group_concat(DISTINCT page) AS pages, sum(impressions) AS impressions FROM gsc_ligne GROUP BY route').fetchall() \
            if db.execute("SELECT 1 FROM sqlite_master WHERE name='gsc_ligne'").fetchone() else []
    for v in vues:
        cle_route = v['route'].replace('.html', '').rstrip('/') + '/'
        if cle_route in plan:
            continue
        g = groupes.setdefault(cle_route, {'route_actuelle': cle_route, 'variantes': [], 'titre': '', 'vue_par': [], 'impressions': 0})
        g['vue_par'].append('search_console');g['impressions'] += v['impressions']
        g['variantes'] += [u for u in v['pages'].split(',') if u not in g['variantes']]
    for g in groupes.values():
        g['destination'], g['decide_le'] = decidees.get(g['route_actuelle'], (None, None))
    return sorted(groupes.values(), key=lambda g: (-g['impressions'], g['route_actuelle']))


def consignes_utilisateur(chemin=None):
    """Les règles décidées par l'utilisateur, toujours données à Nina (peu nombreuses, elles font foi)."""
    try:
        with _db(chemin) as db:
            return [r['texte'] for r in db.execute("SELECT texte FROM ref_regle WHERE provenance LIKE 'decision:consigne:%' ORDER BY id")]
    except Exception:  # cerveau absent ou en cours de reconstruction : la réponse reste possible sans elles
        return []


def regles(chemin=None):
    with _db(chemin) as db:
        return {'regles': _lignes(db, 'SELECT section, texte FROM ref_regle ORDER BY id'), 'gabarits': _lignes(db, 'SELECT nom, pages, blocs FROM ref_gabarit')}


# Graphe des liens -----------------------------------------------------------------------------------------------------

def _graphe(db, statut='a_construire', avec_globaux=True):
    """Arêtes page → page. Les liens globaux (« * ») sont présents sur toutes les pages du site."""
    noeuds = {r for (r,) in db.execute('SELECT route FROM ref_page WHERE statut=?' if statut else 'SELECT route FROM ref_page', (statut,) if statut else ())}
    aretes = defaultdict(set)
    globaux = set()
    for d, a, portee in db.execute("SELECT depart, arrivee, portee FROM ref_lien WHERE arrivee LIKE '/%'"):
        if a not in noeuds:
            continue
        if d == '*':
            globaux.add(a)
        elif d in noeuds and (avec_globaux or portee != 'global'):
            aretes[d].add(a)
    if avec_globaux:
        for n in noeuds:
            aretes[n] |= globaux - {n}
    return noeuds, aretes


def profondeur(statut='a_construire', chemin=None):
    """Nombre de clics depuis l'accueil (parcours en largeur). Rend la profondeur de chaque page et les inatteignables."""
    with _db(chemin) as db:
        noeuds, aretes = _graphe(db, statut)
    distance = {'/': 0};file = deque(['/'])
    while file:
        n = file.popleft()
        for v in aretes.get(n, ()):
            if v not in distance:
                distance[v] = distance[n] + 1;file.append(v)
    return {'profondeur': dict(sorted(distance.items(), key=lambda x: (-x[1], x[0]))), 'max': max(distance.values()), 'inatteignables': sorted(noeuds - set(distance))}


def orphelines(statut='a_construire', chemin=None):
    """Pages sans aucun lien entrant depuis le contenu d'une autre page (menu et pied de page exclus)."""
    with _db(chemin) as db:
        noeuds, aretes = _graphe(db, statut, avec_globaux=False)
        optionnelles = {r for (r,) in db.execute('SELECT route FROM ref_page WHERE optionnelle=1')}
    entrants = defaultdict(int)
    for d, cibles in aretes.items():
        for a in cibles:
            if a != d:
                entrants[a] += 1
        globaux = {a for (a,) in db.execute("SELECT arrivee FROM ref_lien WHERE depart='*'")}
    # Une page liée seulement depuis l'en-tête ou le pied de page (pages légales, à propos) n'est pas une anomalie : on le signale.
    return [{'route': n, 'optionnelle': n in optionnelles, 'liee_par_menu_ou_pied': n in globaux} for n in sorted(noeuds) if n != '/' and not entrants[n]]


def pagerank(statut='a_construire', iterations=50, amortissement=0.85, limite=20, chemin=None):
    """PageRank interne simple : quelles pages concentrent la force des liens."""
    with _db(chemin) as db:
        noeuds, aretes = _graphe(db, statut)
    n = len(noeuds);rang = {x: 1 / n for x in noeuds}
    for _ in range(iterations):
        suivant = {x: (1 - amortissement) / n for x in noeuds}
        for x in noeuds:
            cibles = aretes.get(x) or noeuds
            part = amortissement * rang[x] / len(cibles)
            for c in cibles:
                suivant[c] += part
        rang = suivant
    return [{'route': x, 'score': round(s * 100, 2)} for x, s in sorted(rang.items(), key=lambda x: -x[1])[:limite]]


def _exception_gabarit(lien):
    """Les liens entre silos que les gabarits prévoient explicitement."""
    emplacement = (lien['emplacement'] or '').lower()
    if 'bouton' in emplacement or lien['arrivee'] in ('/devis/', '/devis-et-tarifs/'):
        return 'bouton principal (devis)'
    if lien['type_depart'] == 'city' and 'plus commandés' in emplacement:
        return 'page ville : « Les plus commandés ici »'
    if lien['type_depart'] in ('pillar', None) and ('voisines' in emplacement or 'piliers proches' in emplacement):
        return 'piliers proches'
    return None


def liens_hors_silo(chemin=None):
    """Liens de contenu entre deux silos. La règle les réserve à l'en-tête, au pied de page et aux « piliers proches » ;
    les exceptions prévues par un gabarit sont comptées à part, pas signalées comme des fautes."""
    with _db(chemin) as db:
        liens = _lignes(db, '''SELECT l.depart, d.silo AS silo_depart, d.type AS type_depart, d.niveau AS niveau_depart, l.arrivee, a.silo AS silo_arrivee, l.emplacement, l.source
                               FROM ref_lien l JOIN ref_page d ON d.route=l.depart JOIN ref_page a ON a.route=l.arrivee
                               WHERE l.portee='contenu' AND d.silo IS NOT NULL AND a.silo IS NOT NULL AND d.silo != a.silo AND d.type IS NOT 'home' ''')
    exceptions, fautes = defaultdict(int), []
    for l in liens:
        if l['type_depart'] is None and l['niveau_depart'] == 'Pilier':
            l['type_depart'] = 'pillar'
        motif = _exception_gabarit(l)
        if motif:
            exceptions[motif] += 1
        else:
            fautes.append(l)
    return {'contraires_a_la_regle': fautes, 'prevus_par_un_gabarit': dict(exceptions)}


def ancres_vers(route, chemin=None):
    with _db(chemin) as db:
        return _lignes(db, "SELECT ancre, count(*) AS fois FROM ref_lien WHERE arrivee=? GROUP BY ancre ORDER BY fois DESC", normaliser_route(route))


def catalogue(chemin=None):
    """Les plateaux de La Belle Table : nom, prix TTC (affiché sur le site) et HT, quantité, convives, format, composition, photo."""
    with _db(chemin) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='ref_produit'").fetchone():
            return {'produits': [], 'remarque': 'catalogue absent du cerveau'}
        return {'produits': _lignes(db, 'SELECT id, nom, prix_ttc, prix_ht, quantite, convives, format, composition, photo FROM ref_produit ORDER BY rowid'),
                'remarque': 'Prix affichés TTC sur le site, livraison en sus. Allergènes et régimes : non renseignés (ERP à venir), ne rien affirmer.'}


def rechercher(question, limite=8, genre=None, chemin=None):
    """Recherche dans les fiches (pages, mots-clés, règles, gabarits, pages concurrentes) par mots et par sens."""
    from coordination import recherche
    return recherche.rechercher(question, limite=limite, genre=genre, chemin=chemin)


def performances_google(jours=28, chemin=None):
    """Search Console : détecteurs du lundi sur les derniers jours disponibles, ou l'état de la connexion si rien n'est branché."""
    from coordination import google_seo
    etat = google_seo.etat(chemin)
    if not etat['lignes']:
        return {'erreur': 'Search Console non branchée : aucune donnée de clics, impressions ou positions', 'etat': etat}
    return {'etat': etat, **google_seo.detecteurs(jours=jours, chemin=chemin)}


def mesures_modifications(chemin=None):
    """Chaque page publiée ou modifiée, mesurée à J+7, J+14 et J+21 contre la semaine d'avant."""
    from coordination import google_seo
    return google_seo.mesurer_modifications(chemin)


# Catalogue des outils, pour l'agent : nom, description en français, paramètres.
OUTILS = {
    'trouver_page': (trouver_page, 'Retrouver une page par son URL, son titre ou un mot-clé approchant.'),
    'plan_page': (plan_page, 'Tout sur une page : fiche, mots-clés placés et emplacement, liens entrants et sortants, enfants, gabarit, règles, état sur le site actuel.'),
    'pages': (pages, 'Lister les pages filtrées par silo, statut (a_construire, vision), phase, type, niveau ou porte.'),
    'silos': (silos, 'Les silos avec leur pilier, leur statut, leur nombre de pages et leur répartition par phase.'),
    'decisions_mots_cles': (decisions_mots_cles, 'Décisions du classeur sur les mots-clés « haut de gamme » : page dédiée, sous-page, etc.'),
    'mot_cle': (mot_cle, "Fiche d'un mot-clé : volume retenu, mesures de chaque source, écarts, pages qui l'accueillent, concurrents positionnés."),
    'mots_cles': (mots_cles, 'Mots-clés filtrés par volume, KD maximal et intention, qu’ils aient une page ou non (colonne a_une_page).'),
    'mots_cles_sans_page': (mots_cles_sans_page, 'Mots-clés sans page, filtrés par volume, KD, intention et pertinence.'),
    'cannibalisation': (cannibalisation, 'Mots-clés visés par plusieurs pages.'),
    'concurrents': (concurrents, 'Comparaison des domaines : mots-clés, trafic estimé, autorité.'),
    'concurrent_sans_page': (concurrent_sans_page, "Mots-clés où un concurrent est positionné et où nous n'avons pas de page."),
    'pages_concurrentes': (pages_concurrentes, "Les pages d'un concurrent qui captent le plus de trafic."),
    'audit_site': (audit_site, 'Le site actuel : URL, problèmes techniques, présence dans le nouveau plan.'),
    'redirections_a_prevoir': (redirections_a_prevoir, 'URL actuelles absentes du nouveau plan, à rediriger.'),
    'regles': (regles, 'Règles de maillage et gabarits de pages.'),
    'profondeur': (profondeur, "Profondeur de clic depuis l'accueil et pages inatteignables."),
    'orphelines': (orphelines, 'Pages sans lien entrant depuis le contenu.'),
    'pagerank': (pagerank, 'Pages qui concentrent la force des liens internes.'),
    'liens_hors_silo': (liens_hors_silo, 'Liens de contenu qui traversent deux silos, contraires à la règle.'),
    'ancres_vers': (ancres_vers, "Ancres utilisées vers une page et leur répétition."),
    'performances_google': (performances_google, 'Search Console : opportunités (positions 8 à 20), baisses, requêtes nouvelles ou perdues, cannibalisation réelle, pages du plan jamais vues.'),
    'mesures_modifications': (mesures_modifications, 'Effet de chaque modification publiée à J+7, J+14 et J+21.'),
    'catalogue': (catalogue, 'Les plateaux du catalogue de La Belle Table : prix TTC et HT, quantité, convives, format, composition, photo.'),
    'rechercher': (rechercher, 'Recherche libre dans les fiches du cerveau (formulation approximative, sujet, règle) ; genre facultatif : page, mot_cle, regle, gabarit, page_concurrente, produit.'),
}


def appeler(nom, **parametres):
    """Point d'entrée unique pour l'agent : rend un JSON, jamais une exception brute."""
    if nom not in OUTILS:
        return json.dumps({'erreur': 'outil inconnu', 'outils': sorted(OUTILS)}, ensure_ascii=False)
    try:
        return json.dumps(OUTILS[nom][0](**parametres), ensure_ascii=False, default=str)
    except (TypeError, ValueError) as exc:
        return json.dumps({'erreur': str(exc)}, ensure_ascii=False)
