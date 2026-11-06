"""Voir le cerveau SEO : graphe façon Obsidian, carte des vecteurs et contrôles « carré ». Tout se calcule sans modèle.

- Graphe : les pages (couleur du silo, taille selon le volume), leurs parentés, leurs liens de contenu, et au besoin leurs mots-clés.
- Carte des vecteurs : projection en deux dimensions (analyse en composantes principales) des fiches indexées ; une page dont le
  vecteur est plus proche du centre d'un autre silo que du sien est signalée « hors de son silo sémantique ».
- Contrôles : chaque garantie du cerveau (lignes lues = stockées, index à jour, maillage…) en chiffres, avec son état.
"""
import json
import urllib.request
import uuid

import numpy

from coordination import cerveau, outils_seo as o, recherche

PALETTE = 8  # couleurs de silos validées ; au-delà, gris (règle de lisibilité)


def _db(chemin=None):
    return cerveau.connecter(chemin or cerveau.BASE)


def graphe(chemin=None):
    """Nœuds et liens pour le graphe : pages, parentés, liens de contenu, mots-clés placés (couches activables)."""
    rangs = {p['route']: p['score'] for p in o.pagerank(limite=1000, chemin=chemin)}
    orphelines = {p['route'] for p in o.orphelines(chemin=chemin) if not p['liee_par_menu_ou_pied']}
    with _db(chemin) as db:
        silos = [dict(r) for r in db.execute("SELECT id, nom, statut FROM ref_silo ORDER BY statut, id")]
        couleur = {s['id']: i for i, s in enumerate(s for s in silos if s['statut'] == 'a_construire')}
        sans_mot = {r[0] for r in db.execute("SELECT route FROM ref_page WHERE mot_cle IS NULL")}
        noeuds = [{'id': p['route'], 'nom': p['titre'] or p['route'], 'genre': 'page', 'type': p['type'] or (p['niveau'] or '').lower(), 'silo': p['silo'],
                   'couleur': couleur.get(p['silo']) if p['statut'] == 'a_construire' and couleur.get(p['silo'], PALETTE) < PALETTE else None,
                   'statut': p['statut'], 'mot_cle': p['mot_cle'], 'volume': p['volume'], 'optionnelle': bool(p['optionnelle']), 'pagerank': rangs.get(p['route']),
                   'alertes': [a for a, ok in [('orpheline', p['route'] in orphelines), ('sans mot-clé', p['route'] in sans_mot and p['type'] not in ('static', 'home'))] if ok]}
                  for p in db.execute('SELECT * FROM ref_page')]
        pages = {n['id'] for n in noeuds}
        liens = [{'source': p['route'], 'target': p['parent'], 'genre': 'parent'} for p in db.execute('SELECT route, parent FROM ref_page WHERE parent IS NOT NULL') if p['parent'] in pages]
        vus = set()
        for l in db.execute("SELECT depart, arrivee, ancre, emplacement FROM ref_lien WHERE portee='contenu' AND depart != '*'"):
            if l['depart'] in pages and l['arrivee'] in pages and (l['depart'], l['arrivee']) not in vus:
                vus.add((l['depart'], l['arrivee']));liens.append({'source': l['depart'], 'target': l['arrivee'], 'genre': 'contenu', 'ancre': l['ancre'], 'emplacement': l['emplacement']})
        mots = {}
        for m in db.execute("SELECT p.cle, p.route, p.emplacement, k.texte, k.volume FROM ref_placement p JOIN ref_mot_cle k ON k.cle=p.cle WHERE p.statut='actif'"):
            if m['route'] in pages:
                mots.setdefault(m['cle'], {'id': 'mot:' + m['cle'], 'nom': m['texte'], 'genre': 'mot_cle', 'volume': m['volume']})
                liens.append({'source': 'mot:' + m['cle'], 'target': m['route'], 'genre': 'mot_cle', 'emplacement': m['emplacement']})
    legende = [{'id': s['id'], 'nom': s['nom'], 'couleur': couleur.get(s['id'])} for s in silos if s['statut'] == 'a_construire']
    return {'noeuds': noeuds + list(mots.values()), 'liens': liens, 'legende': legende}


GENRES_CARTE = {'home': 'accueil', 'pillar': 'mere', 'category': 'mere', 'page': 'fille', 'light': 'fille', 'city': 'page', 'guide': 'article', 'static': 'page'}


def arbre(chemin=None):
    """Le site à construire au format de la carte interactive (front/statique/carte.js) : arborescence par silo, boîtes lisibles,
    maillage de contenu en liens transversaux (affichés au survol). Pages optionnelles en pointillés, pages du site actuel « existant »."""
    from coordination import rendus
    with _db(chemin) as db:
        silos = [dict(r) for r in db.execute("SELECT id, nom FROM ref_silo WHERE statut='a_construire' ORDER BY id")]
        pages = [dict(r) for r in db.execute("SELECT * FROM ref_page WHERE statut='a_construire' ORDER BY route")]
        actuelles = {r[0] for r in db.execute('SELECT route FROM ref_audit_page')}
        liens = db.execute("SELECT DISTINCT depart, arrivee, ancre FROM ref_lien WHERE portee='contenu' AND source='architecture'").fetchall()
    ident = {p['route']: f'p{i}' for i, p in enumerate(pages)}
    noeuds = [{'id': ident[p['route']], 'titre': (p['titre'] or p['route'])[:80], 'parent': ident.get(p['parent']), 'groupe': p['silo'] if p['silo'] in {s['id'] for s in silos} else None,
               'genre': GENRES_CARTE.get(p['type'], 'page'), 'statut': 'existant' if p['route'] in actuelles else 'conditionnel' if p['optionnelle'] else 'propose',
               'url': p['route'], 'detail': ' · '.join(x for x in [('mot-clé : ' + p['mot_cle']) if p['mot_cle'] else '', f"{p['volume']} recherches/mois" if p['volume'] is not None else '', ('H1 : ' + p['h1']) if p['h1'] else ''] if x)[:300]}
              for p in pages]
    parents = {n['id']: n['parent'] for n in noeuds}
    transversaux = [{'de': ident[a], 'vers': ident[b], 'ancre': (ancre or '')[:80]} for a, b, ancre in liens
                    if a in ident and b in ident and parents.get(ident[b]) != ident[a] and parents.get(ident[a]) != ident[b]]
    _regrouper_hors_silo(noeuds)
    carte = {'titre': 'Architecture du site à construire', 'groupes': [{'id': s['id'], 'nom': s['nom']} for s in silos], 'noeuds': noeuds, 'liens': transversaux}
    return {'donnees': carte, 'lignes': rendus.lignes(carte)}


def _regrouper_hors_silo(noeuds):
    """Affichage seulement : sous l'accueil, les pages sans silo (pratiques, guides) sont rangées sous deux boîtes repliables,
    pour que la carte s'ouvre sur les piliers. Le plan du site et les liens ne changent pas."""
    accueil = next((n['id'] for n in noeuds if n['genre'] == 'accueil'), None)
    familles = {'article': ('g-guides', 'Guides'), 'page': ('g-pratiques', 'Pages pratiques')}
    rangees = {}
    for n in noeuds:
        if accueil and n['parent'] == accueil and n['groupe'] is None and n['genre'] in familles:
            rangees.setdefault(familles[n['genre']], []).append(n)
    for (ident, titre), membres in rangees.items():
        if len(membres) < 2:
            continue
        for n in membres:
            n['parent'] = ident
        noeuds.append({'id': ident, 'titre': titre, 'parent': accueil, 'groupe': None, 'genre': 'groupe', 'statut': 'propose', 'url': '', 'sources': [],
                       'detail': f'Regroupement d’affichage, pas une page : {len(membres)} pages liées depuis l’accueil, le menu ou le pied de page.'})


def _qdrant(url, donnees=None):
    requete = urllib.request.Request(url, data=json.dumps(donnees).encode() if donnees is not None else None, method='POST' if donnees is not None else 'GET',
                                     headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(requete, timeout=60) as r:
        return json.loads(r.read())


def _vecteurs(modele):
    nom = recherche.collection(modele);points, suite = [], None
    while True:
        corps = {'limit': 512, 'with_payload': True, 'with_vector': True, **({'offset': suite} if suite else {})}
        r = _qdrant(f'{recherche.QDRANT}/collections/{nom}/points/scroll', corps)['result']
        points += r['points'];suite = r.get('next_page_offset')
        if not suite:
            return points


def tsne(matrice, perplexite=30.0, iterations=750, graine=7):
    """t-SNE exact (van der Maaten, 2008), en numpy : les voisins de sens restent voisins sur la carte, les groupes se séparent.
    Initialisation par ACP pour garder la structure globale ; exagération précoce sur les 250 premières itérations."""
    n = len(matrice)
    x = matrice - matrice.mean(axis=0)
    u, s, vt = numpy.linalg.svd(x, full_matrices=False)
    x = x @ vt[:50].T
    somme = (x ** 2).sum(axis=1)
    distances = numpy.maximum(somme[:, None] + somme[None, :] - 2 * x @ x.T, 0)
    cible = numpy.log(perplexite);p = numpy.zeros((n, n))
    for i in range(n):
        d = numpy.delete(distances[i], i);beta, bas, haut = 1.0, 0.0, numpy.inf
        for _ in range(60):
            e = numpy.exp(-(d - d.min()) * beta);somme_e = e.sum();h = numpy.log(somme_e) + beta * (d - d.min()) @ e / somme_e
            if abs(h - cible) < 1e-4:
                break
            if h > cible:
                bas = beta;beta = beta * 2 if haut == numpy.inf else (beta + haut) / 2
            else:
                haut = beta;beta = (beta + bas) / 2
        p[i, numpy.arange(n) != i] = e / somme_e
    p = numpy.maximum((p + p.T) / (2 * n), 1e-12)
    y = (x[:, :2] / numpy.std(x[:, 0]) * 1e-4).astype(float)
    vitesse = numpy.zeros_like(y);gain = numpy.ones_like(y);pas = max(n / 12, 50)
    for t in range(iterations):
        exageration = 12.0 if t < 250 else 1.0;elan = 0.5 if t < 250 else 0.8
        sy = (y ** 2).sum(axis=1);num = 1 / (1 + numpy.maximum(sy[:, None] + sy[None, :] - 2 * y @ y.T, 0));numpy.fill_diagonal(num, 0)
        q = numpy.maximum(num / num.sum(), 1e-12)
        pq = (exageration * p - q) * num
        gradient = 4 * ((numpy.diag(pq.sum(axis=1)) - pq) @ y)
        gain = numpy.where(numpy.sign(gradient) != numpy.sign(vitesse), gain + 0.2, gain * 0.8).clip(0.01)
        vitesse = elan * vitesse - pas * gain * gradient
        y = y + vitesse;y -= y.mean(axis=0)
    return y


def carte_vecteurs(modele=None, chemin=None):
    """Projection 2D des fiches et pages hors de leur silo sémantique. Rend aussi la part de variance conservée."""
    modele = modele or recherche.modele_actif(chemin)
    if not modele:
        return {'erreur': 'aucun modèle d’embeddings choisi'}
    points = _vecteurs(modele)
    if not points:
        return {'erreur': 'index vide : lancer ops/importer-cerveau.py'}
    with _db(chemin) as db:
        pages = {r['route']: dict(r) for r in db.execute("SELECT route, titre, silo, statut, type FROM ref_page")}
        noms_silos = {r['id']: r['nom'] for r in db.execute('SELECT id, nom FROM ref_silo')}
    matrice = numpy.array([p['vector'] for p in points], dtype=float)
    matrice /= numpy.linalg.norm(matrice, axis=1, keepdims=True)
    plan = tsne(matrice)
    # Une projection propre aux pages : quand on ne regarde qu'elles, les 1 300 autres fiches ne doivent pas les tasser.
    rang_pages = [i for i, p in enumerate(points) if p['payload']['genre'] == 'page']
    plan_pages = dict(zip(rang_pages, tsne(matrice[rang_pages], perplexite=15.0)))
    hors_silo = cohesion_silos(modele, pages, noms_silos, chemin)
    sortie = []
    for i, (p, (x, y)) in enumerate(zip(points, plan)):
        fiche, genre = p['payload']['fiche'], p['payload']['genre']
        px, py = plan_pages.get(i, (None, None))
        page = pages.get(p['payload']['entite']) if genre == 'page' else None
        sortie.append({'fiche': fiche, 'genre': genre, 'x': round(float(x), 3), 'y': round(float(y), 3),
                       'px': None if px is None else round(float(px), 3), 'py': None if py is None else round(float(py), 3), 'nom': (page or {}).get('titre') or p['payload']['entite'],
                       'route': p['payload']['entite'] if genre == 'page' else None, 'silo': (page or {}).get('silo'), 'statut': (page or {}).get('statut'),
                       'type': (page or {}).get('type')})
    return {'modele': modele, 'projection': 't-SNE', 'points': sortie, 'hors_silo': sorted(hors_silo, key=lambda h: -h['ecart'])}


def carte_en_cache(chemin=None):
    """La carte se calcule en une trentaine de secondes : gardée sur disque tant que l'index et le référentiel ne changent pas."""
    modele = recherche.modele_actif(chemin)
    with _db(chemin) as db:
        trace = db.execute('SELECT empreinte FROM ref_index WHERE modele=?', (modele or '',)).fetchone()
    if not trace:
        return carte_vecteurs(modele, chemin)
    fichier = cerveau.DOSSIER / f"carte-{recherche.collection(modele)}-{trace[0]}.json"
    if fichier.is_file():
        return json.loads(fichier.read_text())
    carte = carte_vecteurs(modele, chemin)
    if 'erreur' not in carte:
        for ancien in cerveau.DOSSIER.glob('carte-*.json'):
            ancien.unlink()
        fichier.write_text(json.dumps(carte, ensure_ascii=False))
    return carte


def cohesion_silos(modele, pages, noms_silos, chemin=None):
    """Pages dont le sens est plus proche d'un autre silo que du leur. Le vecteur de test ne contient pas le nom du silo
    (sinon il tirerait chaque page vers le bon silo) : seulement le titre, le mot-clé principal et les mots-clés placés.
    Chaque page est comparée au centre de son silo calculé sans elle."""
    with _db(chemin) as db:
        mots = {}
        for r in db.execute("SELECT p.route, k.texte FROM ref_placement p JOIN ref_mot_cle k ON k.cle=p.cle WHERE p.statut='actif' ORDER BY k.volume DESC"):
            mots.setdefault(r['route'], []).append(r['texte'])
        lignes = [dict(r) for r in db.execute("SELECT route, titre, mot_cle, silo FROM ref_page WHERE statut='a_construire' AND silo IS NOT NULL")]
    textes = [' ; '.join(dict.fromkeys([l['titre'] or '', l['mot_cle'] or '', *mots.get(l['route'], [])[:8]])) for l in lignes]
    vecteurs = numpy.array(recherche.plonger(modele, textes), dtype=float)
    vecteurs /= numpy.linalg.norm(vecteurs, axis=1, keepdims=True)
    par_silo = {}
    for i, l in enumerate(lignes):
        par_silo.setdefault(l['silo'], []).append(i)
    sommes = {s: vecteurs[ix].sum(axis=0) for s, ix in par_silo.items() if len(ix) >= 3}
    hors = []
    for i, l in enumerate(lignes):
        if l['silo'] not in sommes:
            continue
        proximites = {}
        for s, somme in sommes.items():
            centre = somme - vecteurs[i] if s == l['silo'] else somme  # le centre de son silo, sans elle
            proximites[s] = float(vecteurs[i] @ (centre / numpy.linalg.norm(centre)))
        plus_proche = max(proximites, key=proximites.get)
        if plus_proche != l['silo']:
            hors.append({'route': l['route'], 'titre': l['titre'], 'silo': noms_silos.get(l['silo']), 'plus_proche_de': noms_silos.get(plus_proche),
                         'ecart': round(proximites[plus_proche] - proximites[l['silo']], 3)})
    return sorted(hors, key=lambda h: -h['ecart'])


def controles(chemin=None):
    """Les garanties du cerveau en chiffres. État : ok, attention ou info."""
    brut = cerveau.resume(chemin or cerveau.BASE)
    resultats = []

    def ajouter(nom, valeur, ok, detail, info=False):
        resultats.append({'nom': nom, 'valeur': valeur, 'etat': 'info' if info else ('ok' if ok else 'attention'), 'detail': detail})
    ajouter('Lignes perdues à l’import', brut['ecarts'], brut['ecarts'] == 0, f"{brut['fichiers']} fichiers, {brut['lignes']} lignes conservées à l’identique")
    with _db(chemin) as db:
        compte = lambda requete: db.execute(requete).fetchone()[0]
        ajouter('Anomalies du référentiel', compte('SELECT count(*) FROM ref_anomalie'), compte('SELECT count(*) FROM ref_anomalie') == 0, 'liens vers une page inconnue, parents inconnus, pages sans mot-clé')
        a_construire, vision = compte("SELECT count(*) FROM ref_page WHERE statut='a_construire'"), compte("SELECT count(*) FROM ref_page WHERE statut='vision'")
        ajouter('Pages', a_construire + vision, True, f'{a_construire} à construire, {vision} en vision', info=True)
        ajouter('Écarts entre sources gardés', compte('SELECT count(*) FROM ref_conflit'), True, 'valeur retenue selon l’ordre de confiance ; les autres restent consultables', info=True)
        ajouter('Mots-clés hors sujet écartés', compte("SELECT count(*) FROM ref_mot_cle WHERE pertinence='hors_sujet'"), True, 'restaurants, recettes, enseignes, villes hors zone… conservés mais non proposés', info=True)
        fiches = compte('SELECT count(*) FROM ref_fiche') if db.execute("SELECT 1 FROM sqlite_master WHERE name='ref_fiche'").fetchone() else 0
        index = db.execute('SELECT * FROM ref_index WHERE modele=?', (recherche.modele_actif(chemin) or '',)).fetchone() if db.execute("SELECT 1 FROM sqlite_master WHERE name='ref_index'").fetchone() else None
    cannibalisation = o.cannibalisation(chemin=chemin)
    ajouter('Cannibalisations à arbitrer', len(cannibalisation['a_arbitrer']), not cannibalisation['a_arbitrer'], f"{cannibalisation['resolues_par_page_dediee']} résolues par une page dédiée")
    hors = o.liens_hors_silo(chemin=chemin)
    ajouter('Liens contraires à la règle des silos', len(hors['contraires_a_la_regle']), not hors['contraires_a_la_regle'],
            ', '.join(f"{l['depart']} → {l['arrivee']}" for l in hors['contraires_a_la_regle'][:3]) or 'aucun ; ' + str(sum(hors['prevus_par_un_gabarit'].values())) + ' prévus par un gabarit')
    p = o.profondeur(chemin=chemin)
    ajouter('Pages inatteignables depuis l’accueil', len(p['inatteignables']), not p['inatteignables'], f"profondeur maximale {p['max']} clics")
    orph = [x for x in o.orphelines(chemin=chemin) if not x['liee_par_menu_ou_pied']]
    ajouter('Pages orphelines', len(orph), not orph, 'sans lien de contenu ni lien du menu ou du pied de page')
    if index:
        try:
            points = _qdrant(f"{recherche.QDRANT}/collections/{index['collection']}")['result']['points_count']
        except (OSError, ValueError, KeyError):
            points = None
        ajouter('Fiches indexées en vecteurs', f'{points} / {fiches}', points == fiches == index['fiches'], f"modèle {index['modele']}, dimension {index['dimension']}, construit le {index['construit_le'][:10]}")
    else:
        ajouter('Fiches indexées en vecteurs', f'0 / {fiches}', False, 'aucun index : choisir un modèle et lancer l’import')
    return resultats


def carre(chemin=None):
    """Vrai si toutes les garanties sont tenues (les informations ne comptent pas)."""
    return all(c['etat'] != 'attention' for c in controles(chemin))
