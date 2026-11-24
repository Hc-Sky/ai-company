"""Cerveau SEO, couche 2 : le référentiel lean, reconstruit entièrement depuis la couche brute, sans modèle.

Règles validées par l'utilisateur le 4 novembre 2026 :
- site-architecture.json fait référence pour le site à construire (pages, gabarits, liens) ;
- le classeur apporte les données SEO (mot-clé, volume, KD, H1, bouton, phase) et la vision long terme (pages absentes du JSON) ;
- une page déplacée entre les deux versions suit le JSON ; SITE-ARCHITECTURE.md donne les règles et les gabarits ;
- aucune valeur n'est écrasée : chaque mesure garde sa source, les écarts vont dans ref_conflit.
Chaque ligne garde sa provenance : fichier, onglet, numéro de ligne de la couche brute.
"""
from collections import defaultdict
import json
import re
import unicodedata
from urllib.parse import urlparse

from coordination import cerveau, historique_site

BOUTIQUE = 'https://order-catering.com/'
# Ordre de confiance des volumes et KD : mesure Keyword Overview, puis le classeur (déjà arbitré), puis les exports bruts.
PRIORITE = ['Keyword Overview', 'Classeur', 'Keyword Strategy Builder', 'Keyword Gap', 'Organic Research']

COLONNES_PAGE = ('route', 'titre', 'type', 'gabarit', 'parent', 'silo', 'statut', 'optionnelle', 'mot_cle', 'volume', 'kd', 'niveau', 'porte', 'phase', 'h1', 'bouton',
                 'ancienne_route', 'provenance')
TABLE_DECISION = "CREATE TABLE IF NOT EXISTS decision(id INTEGER PRIMARY KEY, genre TEXT NOT NULL, cle TEXT NOT NULL, valeur TEXT NOT NULL, decide_le TEXT NOT NULL, note TEXT NOT NULL DEFAULT '', UNIQUE(genre, cle))"
SCHEMA = '''
DROP TABLE IF EXISTS ref_silo; DROP TABLE IF EXISTS ref_page; DROP TABLE IF EXISTS ref_lien; DROP TABLE IF EXISTS ref_mot_cle;
DROP TABLE IF EXISTS ref_mesure; DROP TABLE IF EXISTS ref_placement; DROP TABLE IF EXISTS ref_conflit; DROP TABLE IF EXISTS ref_concurrent;
DROP TABLE IF EXISTS ref_position; DROP TABLE IF EXISTS ref_page_concurrente; DROP TABLE IF EXISTS ref_serp; DROP TABLE IF EXISTS ref_audit_page;
DROP TABLE IF EXISTS ref_audit_probleme; DROP TABLE IF EXISTS ref_redirection; DROP TABLE IF EXISTS ref_regle; DROP TABLE IF EXISTS ref_gabarit; DROP TABLE IF EXISTS ref_anomalie; DROP TABLE IF EXISTS ref_produit;
CREATE TABLE ref_silo(id TEXT PRIMARY KEY, nom TEXT NOT NULL, pilier TEXT, statut TEXT NOT NULL);
CREATE TABLE ref_page(route TEXT PRIMARY KEY, titre TEXT, type TEXT, gabarit TEXT, parent TEXT, silo TEXT, statut TEXT NOT NULL, optionnelle INTEGER NOT NULL DEFAULT 0,
  mot_cle TEXT, volume INTEGER, kd REAL, niveau TEXT, porte TEXT, phase TEXT, h1 TEXT, bouton TEXT, ancienne_route TEXT, provenance TEXT NOT NULL,
  title TEXT, description TEXT, publication TEXT);
CREATE TABLE ref_lien(depart TEXT NOT NULL, arrivee TEXT NOT NULL, ancre TEXT, emplacement TEXT, portee TEXT NOT NULL, source TEXT NOT NULL, provenance TEXT NOT NULL);
CREATE TABLE ref_mot_cle(cle TEXT PRIMARY KEY, texte TEXT NOT NULL, volume INTEGER, kd REAL, cpc REAL, intention TEXT, source_retenue TEXT, nb_sources INTEGER NOT NULL, pertinence TEXT, motif TEXT);
CREATE TABLE ref_mesure(cle TEXT NOT NULL, texte TEXT NOT NULL, source TEXT NOT NULL, volume INTEGER, kd REAL, cpc REAL, intention TEXT, date TEXT, detail TEXT, provenance TEXT NOT NULL);
CREATE TABLE ref_placement(cle TEXT NOT NULL, route TEXT NOT NULL, emplacement TEXT NOT NULL, page_propre TEXT, source TEXT NOT NULL, provenance TEXT NOT NULL, statut TEXT NOT NULL DEFAULT 'actif', motif TEXT);
CREATE TABLE ref_conflit(entite TEXT NOT NULL, cle TEXT NOT NULL, champ TEXT NOT NULL, retenu TEXT, valeurs TEXT NOT NULL);
CREATE TABLE ref_concurrent(domaine TEXT PRIMARY KEY, type TEXT, mots_cles INTEGER, trafic INTEGER, autorite INTEGER, date TEXT, provenance TEXT NOT NULL);
CREATE TABLE ref_position(domaine TEXT NOT NULL, cle TEXT NOT NULL, texte TEXT NOT NULL, position INTEGER, volume INTEGER, url TEXT, trafic REAL, kd REAL, source TEXT NOT NULL, provenance TEXT NOT NULL);
CREATE TABLE ref_page_concurrente(domaine TEXT NOT NULL, url TEXT NOT NULL, mots_cles INTEGER, trafic REAL, part REAL, provenance TEXT NOT NULL);
CREATE TABLE ref_serp(cle TEXT NOT NULL, texte TEXT NOT NULL, rang INTEGER, domaine TEXT, provenance TEXT NOT NULL);
CREATE TABLE ref_audit_page(url TEXT PRIMARY KEY, route TEXT, titre TEXT, statut_http TEXT, profondeur TEXT, liens_entrants TEXT, liens_sortants TEXT, description TEXT, provenance TEXT NOT NULL);
CREATE TABLE ref_audit_probleme(url TEXT NOT NULL, probleme TEXT NOT NULL, valeur TEXT NOT NULL, provenance TEXT NOT NULL);
CREATE TABLE ref_redirection(ancienne TEXT PRIMARY KEY, nouvelle TEXT NOT NULL, decide_le TEXT NOT NULL);
CREATE TABLE ref_regle(id INTEGER PRIMARY KEY, section TEXT NOT NULL, texte TEXT NOT NULL, provenance TEXT NOT NULL);
CREATE TABLE ref_gabarit(nom TEXT PRIMARY KEY, pages TEXT, blocs TEXT NOT NULL, provenance TEXT NOT NULL);
CREATE TABLE ref_anomalie(genre TEXT NOT NULL, cle TEXT NOT NULL, detail TEXT NOT NULL);
CREATE TABLE ref_produit(id TEXT PRIMARY KEY, nom TEXT NOT NULL, prix_ttc REAL, prix_ht REAL, quantite TEXT, convives TEXT, format TEXT, composition TEXT,
  photo TEXT, provenance TEXT NOT NULL);
'''


def decider(genre, cle_decision, valeur, note='', chemin=cerveau.BASE):
    """Enregistre une décision de l'utilisateur. Elle survit aux reconstructions et s'applique à chacune."""
    from datetime import date
    with cerveau.connecter(chemin) as db:
        db.execute(TABLE_DECISION);historique_site.assurer(db)  # chaque changement est consigné (historique du site)
        db.execute('INSERT INTO decision(genre, cle, valeur, decide_le, note) VALUES(?,?,?,?,?) ON CONFLICT(genre, cle) DO UPDATE SET valeur=excluded.valeur, decide_le=excluded.decide_le, note=excluded.note',
                   (genre, cle_decision, json.dumps(valeur, ensure_ascii=False), date.today().isoformat(), note))


def retirer_decision(genre, cle_decision, chemin=cerveau.BASE):
    """Annule une décision (ex. rouvrir une page fusionnée) ; la prochaine reconstruction revient à l'état sans elle."""
    with cerveau.connecter(chemin) as db:
        db.execute(TABLE_DECISION);historique_site.assurer(db)
        return db.execute('DELETE FROM decision WHERE genre=? AND cle=?', (genre, cle_decision)).rowcount


def decisions(db, genre):
    return {r['cle']: (json.loads(r['valeur']), r['decide_le']) for r in db.execute('SELECT cle, valeur, decide_le FROM decision WHERE genre=?', (genre,))}


def cle(texte):
    """Clé de rapprochement : minuscules, sans accents, apostrophes et espaces unifiés. « Planche Apéro » = « planche apero »."""
    t = re.sub(r"[’'‘`´]", ' ', str(texte or ''))  # « traiteur d’entreprise » = « traiteur d entreprise »
    t = unicodedata.normalize('NFKD', t).encode('ascii', 'ignore').decode().lower()
    return ' '.join(re.sub(r"[^a-z0-9]+", ' ', t).split())


def route(valeur):
    """Chemin normalisé : /segment/…/ en minuscules ; une URL complète devient son chemin."""
    v = str(valeur or '').strip()
    if not v:
        return ''
    if v.startswith('@shop'):
        return BOUTIQUE  # notation du classeur pour la boutique externe
    if v.startswith('http'):
        v = urlparse(v).path or '/'
    v = '/' + v.strip('/').lower() + '/' if v.strip('/') else '/'
    return v


def nombre(valeur, entier=True):
    v = str(valeur or '').replace(' ', '').replace('\xa0', '').replace(' ', '').replace(',', '.')
    if v in {'', '-', 'n/a', 'na'}:
        return None
    try:
        x = float(v)
    except ValueError:
        return None
    return int(round(x)) if entier else x


def _dernier(db, nom):
    ligne = db.execute('SELECT id FROM fichier_source WHERE nom=? ORDER BY id DESC LIMIT 1', (nom,)).fetchone()
    if not ligne:
        raise cerveau.ImportRefuse('source absente de la couche brute : ' + nom)
    return ligne['id']


def table(db, nom, onglet='csv'):
    """Les lignes d'un onglet, en dictionnaires, avec leur provenance (f<id>:<onglet>:<ligne>)."""
    fid = _dernier(db, nom)
    lignes = db.execute('SELECT numero, cellules FROM ligne_brute WHERE fichier_id=? AND onglet=? ORDER BY numero', (fid, onglet)).fetchall()
    entete = json.loads(lignes[0]['cellules'])
    sortie = []
    for l in lignes[1:]:
        cellules = json.loads(l['cellules'])
        if not any(c.strip() for c in cellules):
            continue
        d = dict(zip(entete, cellules + [''] * (len(entete) - len(cellules))))
        d['_prov'] = f'f{fid}:{onglet}:{l["numero"]}'
        sortie.append(d)
    return sortie


ABSENTES = []


def facultative(db, nom, onglet='csv'):
    """Une source utile mais pas indispensable : absente, elle est signalée dans le bilan au lieu de bloquer."""
    try:
        return table(db, nom, onglet)
    except cerveau.ImportRefuse:
        ABSENTES.append(nom)
        return []


def document(db, nom):
    fid = _dernier(db, nom)
    return db.execute("SELECT texte FROM document_brut WHERE fichier_id=? AND partie='texte'", (fid,)).fetchone()['texte'], f'f{fid}'


def construire(chemin=cerveau.BASE):
    """Reconstruit tout le référentiel. Rend un bilan chiffré ; rien de la couche brute n'est modifié."""
    with cerveau.connecter(chemin) as db:
        db.executescript(SCHEMA);db.execute(TABLE_DECISION)
        bilan = {};ABSENTES.clear()
        architecture, prov_json = document(db, 'site-architecture.json')
        architecture = json.loads(architecture)
        pages_x = table(db, 'LBT_plan_du_site_data.xlsx', 'Pages')
        _pages(db, architecture, prov_json, pages_x, bilan)
        _liens(db, architecture, prov_json, bilan)
        _pages_ajoutees(db, bilan)
        _creations(db, bilan)
        _mots_cles(db, bilan)
        _fusions(db, bilan)
        _concurrence(db, bilan)
        _audit(db, bilan)
        _regles(db, bilan)
        _consignes(db, bilan)
        _produits(db, bilan)
        _fiches_produit(db, bilan)
        _contenus(db, bilan)
        _redirections(db)
        _controles(db, bilan)
        bilan['sources_absentes'] = sorted(set(ABSENTES))
        return bilan


def _pages(db, architecture, prov_json, pages_x, bilan):
    json_pages = {route(p['route']): p for p in architecture['pages']}
    xlsx = {route(p['URL']): p for p in pages_x if p.get('URL')}
    derniers = defaultdict(list)
    for r in json_pages:
        derniers[r.rstrip('/').split('/')[-1]].append(r)
    deplacees = {}
    for r in set(xlsx) - set(json_pages):
        candidats = derniers.get(r.rstrip('/').split('/')[-1], [])
        # Déplacée seulement si la cible n'existe pas déjà dans le classeur (sinon ce sont deux pages distinctes).
        if len(candidats) == 1 and r != '/' and candidats[0] not in xlsx:
            deplacees[r] = candidats[0]
    # Silos : les identifiants du JSON, nommés par leur pilier ; ceux du classeur seul deviennent des silos « vision ».
    silos = {}
    for p in architecture['pages']:
        if p.get('type') == 'pillar' and p.get('silo'):
            silos[p['silo']] = (p['title'], route(p['route']), 'a_construire')
    nom_vers_id = {}
    for r, p in xlsx.items():
        if p.get('Niveau') == 'Pilier' and p.get('Silo'):
            cible = json_pages.get(r) or json_pages.get(deplacees.get(r, ''))
            nom_vers_id[p['Silo']] = cible['silo'] if cible and cible.get('silo') else cle(p['Silo']).replace(' ', '-')
            silos.setdefault(nom_vers_id[p['Silo']], (p['Silo'], r, 'vision'))
    for r, p in xlsx.items():
        # Seules les pages de la vision créent des silos : celles du JSON gardent le silo du JSON.
        if r in json_pages or r in deplacees:
            continue
        if p.get('Silo') and p['Silo'] not in nom_vers_id:
            nom_vers_id[p['Silo']] = cle(p['Silo']).replace(' ', '-')
            silos.setdefault(nom_vers_id[p['Silo']], (p['Silo'], None, 'vision'))
    db.executemany('INSERT INTO ref_silo VALUES(?,?,?,?)', [(i, n, pil, st) for i, (n, pil, st) in sorted(silos.items())])

    def donnees_classeur(p):
        return {'mot_cle': p.get('Mot-clé principal') or None, 'volume': nombre(p.get('Volume/mois')), 'kd': nombre(p.get('KD'), False), 'niveau': p.get('Niveau') or None,
                'porte': p.get('Porte') or None, 'phase': p.get('Phase') or None, 'h1': p.get('H1 proposé') or None, 'bouton': p.get('Bouton principal') or None}
    inverse = {v: k for k, v in deplacees.items()}
    lignes = []
    for r, p in json_pages.items():
        x = xlsx.get(r) or xlsx.get(inverse.get(r, ''))
        d = donnees_classeur(x) if x else {}
        prov = [prov_json + ':pages:' + r] + ([x['_prov']] if x else [])
        lignes.append((r, p.get('title'), p.get('type'), p.get('template'), route(p['parent']) if p.get('parent') else None, p.get('silo'), 'a_construire', 1 if p.get('optional') else 0,
                       d.get('mot_cle'), d.get('volume'), d.get('kd'), d.get('niveau'), d.get('porte'), d.get('phase'), d.get('h1'), d.get('bouton'), inverse.get(r), json.dumps(prov)))
    for r, x in xlsx.items():
        if r in json_pages or r in deplacees:
            continue
        d = donnees_classeur(x)
        lignes.append((r, x.get('Mot-clé principal'), None, None, route(x.get('Page parente')) or None, nom_vers_id.get(x.get('Silo')), 'vision', 0,
                       d['mot_cle'], d['volume'], d['kd'], d['niveau'], d['porte'], d['phase'], d['h1'], d['bouton'], None, json.dumps([x['_prov']])))
    db.executemany('INSERT INTO ref_page(' + ', '.join(COLONNES_PAGE) + ') VALUES(' + ','.join('?' * len(COLONNES_PAGE)) + ')', lignes)
    bilan['pages'] = {'a_construire': len(json_pages), 'vision': sum(l[6] == 'vision' for l in lignes), 'deplacees': deplacees}


def _liens(db, architecture, prov_json, bilan):
    lignes = []
    for p in architecture['pages']:
        for l in p.get('links', []):
            lignes.append((route(p['route']), route(l['to']) if not str(l['to']).startswith('http') else l['to'], l.get('anchor'), l.get('where'), 'contenu', 'architecture', prov_json + ':pages:' + p['route']))
    g = architecture['global']
    for item in g.get('header', []):
        cibles = item['dropdown'] if isinstance(item.get('dropdown'), list) else [item['to']] if item.get('to') else []
        for t in cibles:
            lignes.append(('*', t if str(t).startswith('http') else route(t), item['label'], 'En-tête', 'global', 'architecture', prov_json + ':global:header'))
    for groupe, cibles in g.get('footer', {}).items():
        for t in cibles:
            if isinstance(t, str) and (t.startswith('/') or t.startswith('http')):
                lignes.append(('*', route(t) if t.startswith('/') else t, None, 'Pied de page › ' + groupe, 'global', 'architecture', prov_json + ':global:footer'))
    # Les liens du classeur ne sont gardés que pour les pages de la vision, absentes du JSON.
    vision = {r for (r,) in db.execute("SELECT route FROM ref_page WHERE statut='vision'")}
    for l in table(db, 'LBT_plan_du_site_data.xlsx', 'Liens'):
        a, b = route(l['URL départ']), route(l['URL arrivée'])
        if a in vision or b in vision:
            lignes.append((a, b, l.get('Texte du lien'), l.get('Emplacement'), 'global' if l.get('Sur toutes les pages') == 'oui' else 'contenu', 'classeur', l['_prov']))
    db.executemany('INSERT INTO ref_lien VALUES(?,?,?,?,?,?,?)', lignes)
    bilan['liens'] = dict(db.execute('SELECT source || \' › \' || portee, count(*) FROM ref_lien GROUP BY 1').fetchall())


def _mesure(lignes, texte, source, volume=None, kd=None, cpc=None, intention=None, date=None, detail=None, prov=''):
    if cle(texte):
        lignes.append((cle(texte), texte.strip(), source, volume, kd, cpc, intention or None, date, detail, json.dumps([prov])))


def _mots_cles(db, bilan):
    mesures, placements = [], []
    for k in facultative(db, 'KeywordOverview_mesures_MCP_echantillon.csv'):
        _mesure(mesures, k['keyword'], 'Keyword Overview', nombre(k['search_volume']), nombre(k['kd'], False), date=k.get('date_capture'), detail=k.get('note'), prov=k['_prov'])
    for p in table(db, 'LBT_plan_du_site_data.xlsx', 'Pages'):
        if p.get('Mot-clé principal'):
            _mesure(mesures, p['Mot-clé principal'], 'Classeur', nombre(p.get('Volume/mois')), nombre(p.get('KD'), False), detail='mot-clé principal de ' + route(p['URL']), prov=p['_prov'])
            placements.append((cle(p['Mot-clé principal']), route(p['URL']), 'principal', None, 'Classeur › Pages', json.dumps([p['_prov']])))
    for k in table(db, 'LBT_plan_du_site_data.xlsx', 'Mots-clés intégrés'):
        _mesure(mesures, k['Mot-clé'], 'Classeur', nombre(k.get('Volume/mois')), nombre(k.get('KD'), False), detail='intégré à ' + route(k.get("Page qui l'accueille (URL)")), prov=k['_prov'])
        placements.append((cle(k['Mot-clé']), route(k.get("Page qui l'accueille (URL)")), k.get('Placement') or 'non précisé', route(k.get('URL sans page propre')) or None, 'Classeur › Mots-clés intégrés', json.dumps([k['_prov']])))
    for k in table(db, 'LBT_plan_du_site_data.xlsx', 'Haut de gamme'):
        _mesure(mesures, k['Mot-clé'], 'Classeur', nombre(k.get('Volume/mois')), nombre(k.get('KD'), False), detail='décision : ' + k.get('Décision', '') + ' (source ' + k.get('Source', '') + ')', prov=k['_prov'])
    for nom in ['KSB_plateaux_aperitifs_2026-10-28.csv', 'KSB_traiteur_entreprise_2026-10-28.csv', 'KSB_yacht_catering_2026-10-28.csv']:
        for k in facultative(db, nom):
            _mesure(mesures, k['Keyword'], 'Keyword Strategy Builder', nombre(k.get('Volume')), nombre(k.get('Keyword Difficulty'), False), nombre(k.get('CPC (USD)'), False), k.get('Intent'), '2026-10-28',
                    'sujet : ' + k.get('Topic', '') + ' › page : ' + k.get('Page', '') + ' (' + k.get('Page type', '') + ')', k['_prov'])
    for k in facultative(db, 'KeywordGap_5_domaines_top20_EXTRAIT.csv'):
        positions = ', '.join(f'{d} {k[d]}' for d in ['toutetbon.fr', 'firmin-traiteur.com', 'tableauxparis.com', 'giry-traiteur.com'] if k.get(d) not in ('', '0'))
        _mesure(mesures, k['mot_cle'], 'Keyword Gap', nombre(k.get('volume_fr')), nombre(k.get('kd'), False), nombre(k.get('cpc_usd'), False), date='2026-10-28', detail='concurrents : ' + positions, prov=k['_prov'])
    db.executemany('INSERT INTO ref_mesure VALUES(?,?,?,?,?,?,?,?,?,?)', mesures)
    db.executemany('INSERT INTO ref_placement(cle, route, emplacement, page_propre, source, provenance) VALUES(?,?,?,?,?,?)', placements)
    # Une fiche par mot-clé : la valeur de la source la plus fiable ; tout écart de volume ou de KD est consigné.
    par_cle = defaultdict(list)
    for m in mesures:
        par_cle[m[0]].append(m)
    fiches, conflits = [], []
    for k, ms in par_cle.items():
        ms.sort(key=lambda m: PRIORITE.index(m[2]))
        texte = next((m[1] for m in ms if m[2] == 'Classeur'), ms[0][1])
        choix = {}
        for champ, i in [('volume', 3), ('kd', 4), ('cpc', 5), ('intention', 6)]:
            valeurs = [(m[2], m[i]) for m in ms if m[i] not in (None, '')]
            choix[champ] = valeurs[0] if valeurs else (None, None)
            distinctes = {v for _, v in valeurs}
            if champ in ('volume', 'kd') and len(distinctes) > 1:
                conflits.append(('mot_cle', k, champ, str(valeurs[0][1]), json.dumps(sorted({f'{s} : {v}' for s, v in valeurs}), ensure_ascii=False)))
        fiches.append((k, texte, choix['volume'][1], choix['kd'][1], choix['cpc'][1], choix['intention'][1], choix['volume'][0], len({m[2] for m in ms})))
    db.executemany('INSERT INTO ref_mot_cle VALUES(?,?,?,?,?,?,?,?,NULL,NULL)', fiches)
    db.executemany('INSERT INTO ref_conflit VALUES(?,?,?,?,?)', conflits)
    # Pages du JSON sans mot-clé du classeur : rapprochement exact de leur titre avec un mot-clé connu.
    rapprochees = 0
    for r, titre in db.execute("SELECT route, titre FROM ref_page WHERE statut='a_construire' AND mot_cle IS NULL").fetchall():
        f = db.execute('SELECT texte, volume, kd FROM ref_mot_cle WHERE cle=?', (cle(titre),)).fetchone()
        if f:
            db.execute('UPDATE ref_page SET mot_cle=?, volume=?, kd=? WHERE route=?', (f['texte'], f['volume'], f['kd'], r))
            db.execute('INSERT INTO ref_placement(cle, route, emplacement, page_propre, source, provenance) VALUES(?,?,?,?,?,?)', (cle(titre), r, 'principal (rapproché par le titre)', None, 'Rapprochement titre', json.dumps([])))
            rapprochees += 1
    _appliquer_variantes(db)
    _appliquer_page_dediee(db)
    _pertinence(db)
    bilan['mots_cles'] = {'fiches': len(fiches), 'mesures': len(mesures), 'placements': len(placements), 'conflits': len(conflits), 'pages_rapprochees_par_titre': rapprochees,
                          'pertinence': dict(db.execute('SELECT pertinence, count(*) FROM ref_mot_cle GROUP BY pertinence').fetchall())}


# Pertinence, règles validées par l'utilisateur le 4 novembre 2026 : placé (a une page), pertinent (vocabulaire des silos ou
# de la zone), hors sujet probable (restaurant, recette, enseigne, marque concurrente, ville hors zone). Rien n'est supprimé.
# Mots forts : ils signent le métier. Mots généraux : utiles en complément, insuffisants seuls (« plat préparé », « livraison à domicile »).
VOCABULAIRE = set('''traiteur traiteurs plateau plateaux apero aperitif aperitifs aperitive dinatoire dinatoires buffet buffets brunch cocktail cocktails planche planches
charcuterie fromage fromages verrine verrines amuse canape canapes mignardise mignardises four fours patisserie seminaire mariage mariages anniversaire bapteme communion
noel reveillon yacht yachts yachting catering provisioning bateau reception receptions evenement evenementiel gastronomique luxe dejeunatoire finger coffret coffrets'''.split())
GENERAL = set('''livraison livre livrer repas dejeuner cuisine plat plats menu menus devis tarif tarifs prix commande commander food box assiette assiettes froid froide
chef evenements soiree fete fetes dessert desserts entreprise entreprises bord'''.split())
ZONE = set('''monaco nice cannes antibes tropez menton juan golfe villefranche beaulieu eze ail mougins grasse frejus raphael maxime ramatuelle cagnes laurent
valbonne sophia mandelieu theoule vence roquebrune beausoleil turbie villeneuve loubet biot cannet riviera azur'''.split())
HORS_ZONE = '''paris lyon nantes reims narbonne bordeaux marseille toulouse lille strasbourg montpellier rennes grenoble toulon nimes dijon angers tours metz nancy rouen caen brest
perpignan avignon limoges rochelle bourges havre aix villeurbanne amiens orleans mulhouse besancon poitiers pau bayonne biarritz annecy chambery clermont'''.split()
HORS_SUJET = {**{v: 'ville hors zone' for v in HORS_ZONE}, 'restaurant': 'restaurant', 'restaurants': 'restaurant', 'recette': 'recette', 'recettes': 'recette',
              'volonte': 'buffet à volonté', 'avis': 'avis', 'leclerc': 'enseigne', 'carrefour': 'enseigne', 'auchan': 'enseigne', 'lidl': 'enseigne', 'picard': 'enseigne',
              'intermarche': 'enseigne', 'metro': 'enseigne', 'u': 'enseigne', 'boucherie': 'commerce', 'boulangerie': 'commerce', 'firmin': 'marque concurrente', 'giry': 'marque concurrente',
              'toutetbon': 'marque concurrente'}
EXPRESSIONS_HORS_SUJET = {'tout est bon': 'marque concurrente', 'tout bon': 'marque concurrente', 'tableaux paris': 'marque concurrente', 'grand buffet': 'restaurant', 'grands buffets': 'restaurant'}


def pertinence(cle_mot, place):
    """(niveau, motif). Une page dans l'architecture prime : un mot-clé placé est toujours retenu."""
    if place:
        return 'place', 'a une page dans l’architecture'
    mots = set(cle_mot.split())
    # Bruit d'export Semrush : expression courte qui répète son mot (« aperitif aperitif », « catering and catering »).
    if len(cle_mot.split()) <= 3 and len(mots) < len(cle_mot.split()):
        return 'hors_sujet', 'mot répété (bruit d’export)'
    for expression, motif in EXPRESSIONS_HORS_SUJET.items():
        if expression in cle_mot:
            return 'hors_sujet', motif
    for mot in sorted(mots):
        if mot in HORS_SUJET:
            return 'hors_sujet', HORS_SUJET[mot]
    if mots & ZONE:
        return 'pertinent', 'zone livrée'
    if mots & VOCABULAIRE:
        return 'pertinent', 'vocabulaire du métier'
    if mots & GENERAL:
        return 'hors_sujet', 'vocabulaire trop général'
    return 'hors_sujet', 'aucun mot du métier'


def _fusions(db, bilan):
    """Décisions « fusion » (13 novembre 2026) : une page qui répète la recherche d'une autre (« plat de charcuterie » et
    « plateau de charcuterie ») ou sans produit derrière (« planche apéro bois ») est absorbée par sa page principale.
    Elle passe au statut « fusionnee » (hors du site), son mot-clé devient une variante de la page principale, les liens
    qui la visaient visent la page principale, ses enfants y sont rattachés. Une cible inconnue ou une boucle : anomalie."""
    fusions = {route(k): route(v['dans']) for k, (v, _d) in decisions(db, 'fusion').items() if isinstance(v, dict) and v.get('dans')}
    dates = {route(k): d for k, (_v, d) in decisions(db, 'fusion').items()}

    def cible(r):
        vues = [r]
        while r in fusions:
            r = fusions[r]
            if r in vues:
                return None
            vues.append(r)
        return r
    faites, anomalies = 0, []
    for r in sorted(fusions):
        dans = cible(r)
        page = db.execute('SELECT statut, provenance FROM ref_page WHERE route=?', (r,)).fetchone()
        if not page or not dans or not db.execute("SELECT 1 FROM ref_page WHERE route=? AND statut='a_construire'", (dans,)).fetchone():
            anomalies.append(('fusion impossible', r, f"décision du {dates[r]} : page ou cible absente des pages à construire, ou boucle"));continue
        prov = json.loads(page['provenance']) + [f'decision:fusion:{dates[r]}:{dans}']
        db.execute("UPDATE ref_page SET statut='fusionnee', provenance=? WHERE route=?", (json.dumps(prov), r))
        db.execute('UPDATE ref_page SET parent=? WHERE parent=?', (dans, r))
        db.execute("UPDATE ref_placement SET route=?, emplacement='variante (page fusionnée)', motif=? WHERE route=?", (dans, f'absorbée depuis {r}', r))
        db.execute('UPDATE ref_lien SET arrivee=?, ancre=(SELECT titre FROM ref_page WHERE route=?) WHERE arrivee=?', (dans, dans, r))  # ancre = titre de la cible
        db.execute('DELETE FROM ref_lien WHERE depart=?', (r,))
        faites += 1
    # Liens devenus inutiles : une page vers elle-même, ou deux fois le même lien au même emplacement.
    db.execute('DELETE FROM ref_lien WHERE depart=arrivee')
    db.execute('DELETE FROM ref_lien WHERE rowid NOT IN (SELECT min(rowid) FROM ref_lien GROUP BY depart, arrivee, emplacement)')
    db.executemany('INSERT INTO ref_anomalie VALUES(?,?,?)', anomalies)
    bilan['fusions'] = faites


def _appliquer_variantes(db):
    """Décisions « variante » : une autre écriture du mot-clé principal d'une page (même recherche pour Google)
    y est rattachée, sans créer de page. Exemple, 6 novembre 2026 : « plateau apero » sur /plateaux-aperitifs/."""
    for k, (valeur, decide_le) in decisions(db, 'variante').items():
        if db.execute('SELECT 1 FROM ref_page WHERE route=?', (valeur['route'],)).fetchone():
            db.execute('INSERT INTO ref_placement(cle, route, emplacement, page_propre, source, provenance, motif) VALUES(?,?,?,?,?,?,?)',
                       (k, valeur['route'], 'variante du mot-clé principal', None, 'Décision', json.dumps([f'decision:variante:{decide_le}']), valeur.get('note')))


def _pages_ajoutees(db, bilan):
    """Décision « page_ajoutee » (13 novembre 2026) : une page voulue par l'utilisateur hors de l'architecture et du classeur
    (ex. page port du yachting) entre dans la vision, avec son mot-clé principal. Une décision « creation » la publie ensuite,
    comme toute page de la vision. Route déjà prise ou parent inconnu : anomalie, rien d'appliqué."""
    faites, anomalies = 0, []
    for cle_decision, (v, decide_le) in decisions(db, 'page_ajoutee').items():
        r = route(cle_decision)
        if not isinstance(v, dict) or not v.get('titre') or db.execute('SELECT 1 FROM ref_page WHERE route=?', (r,)).fetchone() \
                or not db.execute('SELECT 1 FROM ref_page WHERE route=?', (route(v.get('parent') or '/'),)).fetchone():
            anomalies.append(('page ajoutée impossible', r, f'décision du {decide_le} : route déjà prise, titre ou parent manquant'));continue
        prov = json.dumps([f'decision:page_ajoutee:{decide_le}'])
        db.execute('INSERT INTO ref_page(' + ', '.join(COLONNES_PAGE) + ') VALUES(' + ','.join('?' * len(COLONNES_PAGE)) + ')',
                   (r, v['titre'], v.get('type') or 'content', v.get('gabarit'), route(v.get('parent') or '/'), v.get('silo'), 'vision', 0, v.get('mot_cle'),
                    v.get('volume'), None, v.get('niveau') or 'Page', v.get('porte'), v.get('phase'), None, v.get('bouton'), None, prov))
        if v.get('mot_cle'):
            db.execute('INSERT INTO ref_placement(cle, route, emplacement, page_propre, source, provenance) VALUES(?,?,?,?,?,?)',
                       (cle(v['mot_cle']), r, 'principal', None, 'Décision', prov))
        faites += 1
    db.executemany('INSERT INTO ref_anomalie VALUES(?,?,?)', anomalies)
    bilan['pages_ajoutees'] = faites


def _creations(db, bilan):
    """Décision « creation » (agence SEO, page validée par l'utilisateur) : une page de la vision devient une page à construire,
    avec son gabarit et son maillage (liens de structure ajoutés à ceux de l'architecture). Hors vision : anomalie, rien d'appliqué."""
    faites = 0
    for cle_decision, (valeur, decide_le) in decisions(db, 'creation').items():
        r = route(cle_decision)
        ligne = db.execute('SELECT statut, provenance FROM ref_page WHERE route=?', (r,)).fetchone()
        if not ligne or ligne['statut'] != 'vision' or not isinstance(valeur, dict) or not valeur.get('gabarit'):
            db.execute('INSERT INTO ref_anomalie VALUES(?,?,?)', ('création impossible', r, f'décision du {decide_le} : page absente de la vision ou gabarit manquant'));continue
        prov = json.loads(ligne['provenance']) + [f'decision:creation:{decide_le}']
        db.execute("UPDATE ref_page SET statut='a_construire', gabarit=?, type=?, provenance=? WHERE route=?",
                   (valeur['gabarit'], valeur.get('type') or 'content', json.dumps(prov), r))
        for l in valeur.get('liens', []):
            db.execute('INSERT INTO ref_lien(depart, arrivee, ancre, emplacement, portee, source, provenance) VALUES(?,?,?,?,?,?,?)',
                       (route(l['depart']), route(l['arrivee']), l.get('ancre'), l['emplacement'], 'contenu', 'architecture', json.dumps([f'decision:creation:{decide_le}'])))
        faites += 1
    bilan['creations'] = faites


def _appliquer_page_dediee(db):
    """Décision du 4 novembre 2026 : quand un mot-clé a sa page dédiée, il en est le principal ; ses autres placements (H2,
    FAQ…) sur d'autres pages sont marqués « remplacés », pas supprimés. La page parente garde un lien vers la page dédiée."""
    if not decisions(db, 'regle').get('page_dediee_prime', (False,))[0]:
        return
    dediees = defaultdict(set)
    for k, r in db.execute("SELECT cle, route FROM ref_placement WHERE emplacement LIKE 'principal%'"):
        dediees[k].add(r)
    for k, routes in dediees.items():
        if len(routes) == 1:
            dediee = next(iter(routes))
            db.execute("UPDATE ref_placement SET statut='remplace', motif=? WHERE cle=? AND route!=? AND emplacement NOT LIKE 'principal%'",
                       ('page dédiée ' + dediee, k, dediee))


def _pertinence(db):
    places = {k for (k,) in db.execute('SELECT DISTINCT cle FROM ref_placement')}
    db.executemany('UPDATE ref_mot_cle SET pertinence=?, motif=? WHERE cle=?', [(*pertinence(k, k in places), k) for (k,) in db.execute('SELECT cle FROM ref_mot_cle').fetchall()])


def _concurrence(db, bilan):
    db.executemany('INSERT INTO ref_concurrent VALUES(?,?,?,?,?,?,?)', [(c['domaine'], c.get('type'), nombre(c.get('mots_cles_fr')), nombre(c.get('trafic_organique_fr_estime')), nombre(c.get('authority_score')), c.get('date_capture'), json.dumps([c['_prov']]))
                                                                       for c in facultative(db, 'domaines_comparaison_metrics_fr.csv')])
    positions = []
    for nom, domaine in [('OrganicResearch_positions_Firmin_top100_fr.csv', 'firmin-traiteur.com'), ('OrganicResearch_positions_Giry_fr.csv', 'giry-traiteur.com'),
                         ('OrganicResearch_positions_TableauxParis_top100_fr.csv', 'tableauxparis.com'), ('OrganicResearch_positions_ToutEtBon_top100_fr.csv', 'toutetbon.fr')]:
        for p in facultative(db, nom):
            positions.append((domaine, cle(p['Keyword']), p['Keyword'], nombre(p.get('Position')), nombre(p.get('Search Volume')), p.get('Url'), nombre(p.get('Traffic'), False), nombre(p.get('Keyword Difficulty'), False), 'Organic Research', json.dumps([p['_prov']])))
    db.executemany('INSERT INTO ref_position VALUES(?,?,?,?,?,?,?,?,?,?)', positions)
    pages = []
    for nom, domaine in [('OrganicResearch_pages_Firmin_top70_fr.csv', 'firmin-traiteur.com'), ('OrganicResearch_pages_Giry_top70_fr.csv', 'giry-traiteur.com'),
                         ('OrganicResearch_pages_TableauxParis_top70_fr.csv', 'tableauxparis.com'), ('OrganicResearch_pages_ToutEtBon_top70_fr.csv', 'toutetbon.fr')]:
        for p in facultative(db, nom):
            pages.append((domaine, p['Url'], nombre(p.get('Number of Keywords')), nombre(p.get('Traffic'), False), nombre(p.get('Traffic (%)'), False), json.dumps([p['_prov']])))
    db.executemany('INSERT INTO ref_page_concurrente VALUES(?,?,?,?,?,?)', pages)
    db.executemany('INSERT INTO ref_serp VALUES(?,?,?,?,?)', [(cle(s['mot_cle']), s['mot_cle'], nombre(s.get('rang')), s.get('domaine'), json.dumps([s['_prov']])) for s in facultative(db, 'SERP_domaines_extraits_top10.csv')])
    bilan['concurrence'] = {'domaines': len(facultative(db, 'domaines_comparaison_metrics_fr.csv')), 'positions': len(positions), 'pages': len(pages)}


def _audit(db, bilan):
    db.executemany('INSERT INTO ref_audit_page VALUES(?,?,?,?,?,?,?,?,?)', [
        (p['Page URL'], route(p['Page URL']), p.get('Page Title'), p.get('HTTP Status Code'), p.get('Crawl Depth'), p.get('Incoming Internal Links'), p.get('Outgoing Internal Links'), p.get('Description'), json.dumps([p['_prov']]))
        for p in facultative(db, 'SiteAudit_pages_2026-10-27.csv')])
    problemes = []
    for p in facultative(db, 'SiteAudit_mega_export_2026-10-27.csv'):
        for colonne, valeur in p.items():
            if colonne not in ('Page URL', '_prov') and valeur not in ('', '0', '-'):
                problemes.append((p['Page URL'], colonne, valeur, json.dumps([p['_prov']])))
    db.executemany('INSERT INTO ref_audit_probleme VALUES(?,?,?,?)', problemes)
    bilan['audit'] = {'pages': db.execute('SELECT count(*) FROM ref_audit_page').fetchone()[0], 'problemes': len(problemes)}


def _redirections(db):
    db.executemany('INSERT INTO ref_redirection VALUES(?,?,?)', [(route(a), v, d) for a, (v, d) in decisions(db, 'redirection').items()])


def _regles(db, bilan):
    try:
        texte, prov = document(db, 'SITE-ARCHITECTURE.md')
    except cerveau.ImportRefuse:
        ABSENTES.append('SITE-ARCHITECTURE.md');bilan['regles'] = {'regles': 0, 'gabarits': 0};return
    sections = re.split(r'^## ', texte, flags=re.M)
    regles, gabarits = [], []
    for s in sections[1:]:
        titre, _, corps = s.partition('\n')
        if titre.startswith('1.') or titre.startswith('2.'):
            for ligne in corps.splitlines():
                if ligne.startswith('- ') or ligne.startswith('**'):
                    regles.append((titre.strip(), ligne.lstrip('- ').strip(), prov + ':' + titre.strip()))
        if titre.startswith('3.'):
            for ligne in corps.splitlines():
                cellules = [c.strip() for c in ligne.strip().strip('|').split('|')]
                if len(cellules) == 3 and cellules[0] not in ('Gabarit', '---') and not set(cellules[0]) <= {'-', ' '}:
                    gabarits.append((cellules[0], cellules[1], cellules[2], prov + ':' + titre.strip()))
    db.executemany('INSERT INTO ref_regle(section, texte, provenance) VALUES(?,?,?)', regles)
    db.executemany('INSERT OR REPLACE INTO ref_gabarit VALUES(?,?,?,?)', gabarits)
    bilan['regles'] = {'regles': len(regles), 'gabarits': len(gabarits)}


SECTION_DECISIONS = 'Décisions de l’utilisateur'
# Textes de page validés par l'utilisateur (décision par route) : ils priment sur le classeur et survivent aux reconstructions.
CONTENUS = {'titre': 'titre', 'h1': 'h1', 'title': 'title', 'description': 'description', 'publication': 'publication'}
PUBLICATIONS = ('lancement', 'plus_tard')


def _contenus(db, bilan):
    """Décisions « titre », « h1 », « title », « description » (texte) et « publication » (« lancement » ou « plus_tard ») d'une page.
    Un titre corrigé (accents, majuscules) corrige aussi les ancres qui le reprenaient : la règle veut ancre = titre de la cible.
    Une décision sur une page absente ou une valeur de publication inconnue va dans ref_anomalie, jamais appliquée en silence."""
    appliques, anomalies = {}, []
    for genre, colonne in CONTENUS.items():
        for cle_decision, (valeur, decide_le) in decisions(db, genre).items():
            r, texte = route(cle_decision), ' '.join(str(valeur or '').split())
            if not db.execute('SELECT 1 FROM ref_page WHERE route=?', (r,)).fetchone():
                anomalies.append(('décision sur une page inconnue', r, f'{genre} du {decide_le}'));continue
            if not texte or (genre == 'publication' and texte not in PUBLICATIONS):
                anomalies.append(('décision de contenu invalide', r, f'{genre} du {decide_le} : « {texte} »'));continue
            ancien, prov = db.execute('SELECT titre, provenance FROM ref_page WHERE route=?', (r,)).fetchone();prov = json.loads(prov)
            db.execute(f'UPDATE ref_page SET {colonne}=?, provenance=? WHERE route=?', (texte, json.dumps(prov + [f'decision:{genre}:{decide_le}']), r))
            if genre == 'titre' and ancien:
                db.execute('UPDATE ref_lien SET ancre=? WHERE arrivee=? AND ancre=?', (texte, r, ancien))
            appliques[genre] = appliques.get(genre, 0) + 1
    db.executemany('INSERT INTO ref_anomalie VALUES(?,?,?)', anomalies)
    bilan['contenus'] = appliques


def _consignes(db, bilan):
    """Décisions « consigne » : règles éditoriales ou de maillage tranchées par l'utilisateur (9 novembre 2026 : orthographe
    correcte malgré les recherches sans accent ; liens contextuels vers FAQ et galerie). Elles rejoignent les règles du site."""
    consignes = [(SECTION_DECISIONS, valeur['texte'], f'decision:consigne:{cle_decision}:{decide_le}')
                 for cle_decision, (valeur, decide_le) in sorted(decisions(db, 'consigne').items())]
    db.executemany('INSERT INTO ref_regle(section, texte, provenance) VALUES(?,?,?)', consignes)
    bilan['consignes'] = len(consignes)


CATALOGUE = 'La_Belle_Table_Catalogue_Entreprises.xlsx'
ONGLET_CATALOGUE = 'Catalogue'


def _produits(db, bilan):
    """Catalogue de La Belle Table (carte entreprises, reçue le 13 novembre 2026) : un plateau par ligne sous l'en-tête « Plateau ».
    Seul l'onglet « Catalogue » est lu : les autres onglets (commissions, repères concurrents) restent dans la couche brute, hors des
    outils de Nina et du site. La photo d'un plateau vient d'une décision « photo_produit » (rapprochement vérifié par l'utilisateur).
    Allergènes et régimes : absents à dessein, ils viendront de l'ERP."""
    try:
        fid = _dernier(db, CATALOGUE)
    except cerveau.ImportRefuse:
        ABSENTES.append(CATALOGUE);bilan['produits'] = 0;return
    lignes = [(r['numero'], json.loads(r['cellules'])) for r in db.execute('SELECT numero, cellules FROM ligne_brute WHERE fichier_id=? AND onglet=? ORDER BY numero', (fid, ONGLET_CATALOGUE))]
    entete, format_, produits = None, None, []
    for numero, cellules in lignes:
        premiere = (cellules[0] if cellules else '').strip()
        if premiere.startswith('Format'):
            format_ = premiere
        elif premiere == 'Plateau':
            entete = [c.strip() for c in cellules]
        elif entete and premiere:
            d = dict(zip(entete, cellules + [''] * (len(entete) - len(cellules))))
            produits.append((cle(premiere).replace(' ', '-'), ' '.join(premiere.split()), nombre(d.get('Prix TTC'), entier=False), nombre(d.get('Prix HT'), entier=False),
                             d.get('Poids net / pièces') or None, d.get('Convives') or None, format_, ' '.join((d.get('Composition proposée') or '').split()) or None,
                             None, f'f{fid}:{ONGLET_CATALOGUE}:{numero}'))
    if not entete:
        raise cerveau.ImportRefuse(f'{CATALOGUE} : en-tête « Plateau » introuvable dans l’onglet {ONGLET_CATALOGUE}')
    db.executemany('INSERT INTO ref_produit VALUES(?,?,?,?,?,?,?,?,?,?)', produits)
    anomalies = []
    for cle_decision, (valeur, decide_le) in decisions(db, 'photo_produit').items():
        if not db.execute('UPDATE ref_produit SET photo=?, provenance=provenance || ? WHERE id=?', (valeur['photo'], f' decision:photo_produit:{decide_le}', cle_decision)).rowcount:
            anomalies.append(('photo pour un produit inconnu', cle_decision, f"photo_produit du {decide_le} : {valeur['photo']}"))
    # Décision « produit » (back-office du site, 13 novembre 2026) : nom, prix TTC, quantité, convives, composition corrigés ;
    # « en_ligne » faux retire le plateau du site (cartes et fiche). Le catalogue brut reste intact.
    for pid, (v, decide_le) in decisions(db, 'produit').items():
        if not db.execute('SELECT 1 FROM ref_produit WHERE id=?', (pid,)).fetchone():
            anomalies.append(('décision sur un produit inconnu', pid, f'produit du {decide_le}'));continue
        if v.get('en_ligne') is False:
            db.execute('DELETE FROM ref_produit WHERE id=?', (pid,));continue
        for champ in ('nom', 'prix_ttc', 'quantite', 'convives', 'composition'):
            if champ in v and v[champ] not in (None, ''):
                db.execute(f'UPDATE ref_produit SET {champ}=?, provenance=provenance || ? WHERE id=?', (v[champ], f' decision:produit:{decide_le}', pid))
    for (pid,) in db.execute('SELECT id FROM ref_produit WHERE photo IS NULL'):
        anomalies.append(('produit sans photo', pid, 'aucune décision photo_produit'))
    for (pid,) in db.execute('SELECT id FROM ref_produit WHERE prix_ttc IS NULL'):
        anomalies.append(('produit sans prix TTC', pid, 'prix TTC illisible dans le catalogue'))
    db.executemany('INSERT INTO ref_anomalie VALUES(?,?,?)', anomalies)
    bilan['produits'] = len(produits)


FICHES = 'fiches_produit'
EMPLACEMENT_FICHES = 'Bloc « Produits »'


def _prix(v):
    return f'{v:.2f}'.replace('.', ',') + ' €'


# Le site n'affiche plus les prix (retours du 24 novembre 2026 : tout passe par le devis) ; les balises n'en donnent donc pas.
PRIX_DANS_LES_BALISES = False


def balises_fiche(p):
    """Title et description d'une fiche produit, tirés du catalogue seul (nom, convives, composition ; prix TTC si
    PRIX_DANS_LES_BALISES) : aucune promesse hors des données. Une décision « title » ou « description » sur la route les remplace."""
    nom = p['nom'];title = f'{nom} : plateau traiteur à partager'
    if len(title) > 60:
        title = f'{nom}, plateau traiteur'
    debut = nom + (f", {_prix(p['prix_ttc'])} TTC hors livraison" if PRIX_DANS_LES_BALISES and p['prix_ttc'] is not None else '')
    debut += f", pour {p['convives']} convives" if p['convives'] else ''  # la quantité reste sur la page : place à la composition
    fin = ' Livré de Monaco à Saint-Tropez.'
    # La composition, élément par élément, tant que la description tient en 155 caractères.
    elements, retenus = re.split(r'[,;.]\s*', (p['composition'] or '').rstrip('.')), []
    for e in (x.strip() for x in elements if x.strip()):
        essai = debut + ' : ' + ', '.join(retenus + [e]) + '.' + fin
        if len(essai) > 155:
            break
        retenus.append(e)
    description = debut + (' : ' + ', '.join(retenus) + '.' if retenus else '.') + fin
    return title, description


def _fiches_produit(db, bilan):
    """Décision « fiches_produit » (accord de l'utilisateur du 13 novembre 2026) : une page par plateau du catalogue, sous le parent
    décidé, gabarit décidé (ProductPage). H1 = nom du plateau ; title et description tirés du catalogue (balises_fiche).
    Pages transverses, sans silo, comme la FAQ et la galerie : les cartes produits de tout le site peuvent les lier sans traverser
    un silo. Le parent les liste (lien de structure, ancre = nom). Une route déjà prise ou un parent absent : anomalie, rien d'appliqué."""
    decision = decisions(db, FICHES).get('catalogue')
    if not decision:
        bilan['fiches_produit'] = 0;return
    valeur, decide_le = decision
    parent = route(valeur.get('parent') or '/plateaux-aperitifs/');gabarit = valeur.get('gabarit') or 'ProductPage'
    ligne = db.execute("SELECT porte, phase FROM ref_page WHERE route=? AND statut='a_construire'", (parent,)).fetchone()
    if not ligne:
        db.execute('INSERT INTO ref_anomalie VALUES(?,?,?)', ('fiches produit impossibles', parent, f'décision du {decide_le} : parent absent des pages à construire'))
        bilan['fiches_produit'] = 0;return
    pages, liens, anomalies = [], [], []
    for p in db.execute('SELECT * FROM ref_produit ORDER BY rowid').fetchall():
        r = route(parent + p['id'])
        if db.execute('SELECT 1 FROM ref_page WHERE route=?', (r,)).fetchone():
            anomalies.append(('fiche produit en conflit', r, 'route déjà occupée par une page du plan'));continue
        title, description = balises_fiche(p)
        prov = json.dumps([p['provenance'], f'decision:{FICHES}:{decide_le}'])
        pages.append((r, p['nom'], 'product', gabarit, parent, None, 'a_construire', 0, None, None, None, 'Page', ligne['porte'], ligne['phase'], p['nom'], 'Commander', None, prov, title, description, None))
        liens.append((parent, r, p['nom'], EMPLACEMENT_FICHES, 'contenu', 'architecture', prov))
    db.executemany('INSERT INTO ref_page(' + ', '.join(COLONNES_PAGE) + ', title, description, publication) VALUES(' + ','.join('?' * (len(COLONNES_PAGE) + 3)) + ')', pages)
    db.executemany('INSERT INTO ref_lien VALUES(?,?,?,?,?,?,?)', liens)
    db.executemany('INSERT INTO ref_anomalie VALUES(?,?,?)', anomalies)
    db.execute('INSERT OR REPLACE INTO ref_gabarit VALUES(?,?,?,?)', (gabarit, str(len(pages)), 'Fil d’Ariane · Fiche (plateau en relief, H1 = nom, composition, quantité, '
               'convives, Commander, devis) · Pièces du plateau · Autres plateaux · CTA devis', f'decision:{FICHES}:{decide_le}'))
    bilan['fiches_produit'] = len(pages)


def _controles(db, bilan):
    """Ce qui mérite un regard humain : jamais corrigé en silence."""
    anomalies = []
    pages = {r for (r,) in db.execute('SELECT route FROM ref_page')}
    for (r,) in db.execute("SELECT route FROM ref_page WHERE statut='a_construire' AND mot_cle IS NULL AND type NOT IN ('static','home','product')"):
        anomalies.append(('page sans mot-clé', r, 'aucun mot-clé dans le classeur ni de titre identique à un mot-clé Semrush'))
    for (a, b) in db.execute("SELECT DISTINCT depart, arrivee FROM ref_lien WHERE arrivee LIKE '/%'"):
        if b not in pages:
            anomalies.append(('lien vers une page inconnue', b, 'depuis ' + a))
    for (r, p) in db.execute('SELECT route, parent FROM ref_page WHERE parent IS NOT NULL'):
        if p not in pages:
            anomalies.append(('parent inconnu', r, 'parent ' + p))
    for (k, n) in db.execute("SELECT cle, count(DISTINCT route) FROM ref_placement WHERE emplacement LIKE 'principal%' GROUP BY cle HAVING count(DISTINCT route) > 1"):
        anomalies.append(('même mot-clé principal sur plusieurs pages', k, str(n) + ' pages'))
    db.executemany('INSERT INTO ref_anomalie VALUES(?,?,?)', anomalies)
    bilan['anomalies'] = dict(db.execute('SELECT genre, count(*) FROM ref_anomalie GROUP BY genre').fetchall())
