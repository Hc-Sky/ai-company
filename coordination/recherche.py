"""Cerveau SEO, couche 3 : recherche dans les textes, par mots (FTS5 français) et par sens (vecteurs Qdrant), fusionnées.

- Les fiches sont fabriquées par code depuis le référentiel, sans modèle : une par page, par mot-clé retenu, par règle,
  par gabarit et par page concurrente. Chacune garde l'entité dont elle vient.
- Le plein texte vit dans SQLite, à côté de la vérité : accents retirés, mots réduits à leur racine française (Snowball).
- Qdrant n'est qu'une copie jetable, reconstructible : un index par modèle d'embeddings, identifiants déterministes.
- La fusion RRF (k = 60) combine les deux classements ; le modèle actif est une décision enregistrée.
"""
from datetime import datetime, timezone
import hashlib
import json
import re
import urllib.request
import uuid

import snowballstemmer

from coordination import cerveau
from coordination.referentiel import cle, decisions, TABLE_DECISION

OLLAMA = 'http://127.0.0.1:11434'
QDRANT = 'http://127.0.0.1:6333'
RRF_K = 60
NAMESPACE = uuid.UUID('6f1b2b2e-3c1f-4c7e-9a49-2b6f0c1d5e10')
# Préfixes recommandés par chaque modèle (cartes de modèle) : la requête et le document ne s'écrivent pas pareil.
MODELES = {
    'nomic-embed-text': {'requete': 'search_query: ', 'document': 'search_document: '},
    'bge-m3': {'requete': '', 'document': ''},
    'qwen3-embedding:0.6b': {'requete': 'Instruct: Given a French SEO search query, retrieve the matching page, keyword or rule card\nQuery: ', 'document': ''},
    'embeddinggemma': {'requete': 'task: search result | query: ', 'document': 'title: none | text: '},
}
RACINE = snowballstemmer.stemmer('french')
SCHEMA = '''
DROP TABLE IF EXISTS ref_fiche; DROP TABLE IF EXISTS fiche_fts;
CREATE TABLE ref_fiche(id TEXT PRIMARY KEY, genre TEXT NOT NULL, entite TEXT NOT NULL, titre TEXT NOT NULL, texte TEXT NOT NULL);
CREATE VIRTUAL TABLE fiche_fts USING fts5(id UNINDEXED, normalise, tokenize='unicode61 remove_diacritics 2');
CREATE TABLE IF NOT EXISTS ref_index(modele TEXT PRIMARY KEY, collection TEXT NOT NULL, fiches INTEGER NOT NULL, empreinte TEXT NOT NULL, dimension INTEGER NOT NULL, construit_le TEXT NOT NULL);
'''


def normaliser(texte):
    """Texte comparable : minuscules, sans accents, chaque mot réduit à sa racine (« planches apéritives » → « planch aperit »)."""
    return ' '.join(RACINE.stemWords(cle(texte).split()))


# Fiches -----------------------------------------------------------------------------------------------------------------

def _fiches(db):
    silos = {r['id']: r['nom'] for r in db.execute('SELECT id, nom FROM ref_silo')}
    fiches = []
    mots_par_page = {}
    for r in db.execute("SELECT p.route, p.emplacement, m.texte FROM ref_placement p JOIN ref_mot_cle m ON m.cle=p.cle WHERE p.statut='actif' ORDER BY m.volume DESC"):
        mots_par_page.setdefault(r['route'], []).append(f"{r['texte']} ({r['emplacement']})")
    enfants = {}
    for r in db.execute('SELECT parent, titre FROM ref_page WHERE parent IS NOT NULL'):
        enfants.setdefault(r['parent'], []).append(r['titre'])
    for p in db.execute('SELECT * FROM ref_page'):
        statut = 'à construire' if p['statut'] == 'a_construire' else 'vision long terme'
        texte = (f"Page « {p['titre']} » ({p['route']}), {p['type'] or p['niveau'] or 'page'}, silo {silos.get(p['silo'], 'aucun')}, {statut}."
                 + (f" Mot-clé principal : {p['mot_cle']}." if p['mot_cle'] else '') + (f" H1 : {p['h1']}." if p['h1'] else '')
                 + (f" Mots-clés : {', '.join(mots_par_page.get(p['route'], [])[:12])}." if mots_par_page.get(p['route']) else '')
                 + (f" Sous-pages : {', '.join(enfants[p['route']][:10])}." if enfants.get(p['route']) else ''))
        fiches.append(('page:' + p['route'], 'page', p['route'], p['titre'] or p['route'], texte))
    for m in db.execute("SELECT * FROM ref_mot_cle WHERE pertinence != 'hors_sujet'"):
        pages = [r[0] for r in db.execute("SELECT route FROM ref_placement WHERE cle=? AND statut='actif'", (m['cle'],))]
        sujets = [r[0] for r in db.execute("SELECT detail FROM ref_mesure WHERE cle=? AND source='Keyword Strategy Builder' LIMIT 2", (m['cle'],))]
        texte = (f"Mot-clé « {m['texte']} »" + (f", {m['volume']} recherches par mois" if m['volume'] is not None else '') + (f", intention {m['intention']}" if m['intention'] else '')
                 + (f". Page : {', '.join(pages)}" if pages else '. Sans page dans l’architecture') + (f". {' ; '.join(sujets)}" if sujets else '') + '.')
        fiches.append(('mot:' + m['cle'], 'mot_cle', m['cle'], m['texte'], texte))
    for r in db.execute('SELECT id, section, texte FROM ref_regle'):
        fiches.append((f"regle:{r['id']}", 'regle', str(r['id']), r['section'], f"Règle de maillage ({r['section']}) : {r['texte']}"))
    for g in db.execute('SELECT * FROM ref_gabarit'):
        fiches.append(('gabarit:' + g['nom'], 'gabarit', g['nom'], g['nom'], f"Gabarit {g['nom']} ({g['pages']} pages) : blocs {g['blocs']}"))
    positions = {}
    for r in db.execute('SELECT url, texte, position FROM ref_position ORDER BY volume DESC'):
        positions.setdefault(r['url'], []).append(f"{r['texte']} ({r['position']})")
    for p in db.execute('SELECT * FROM ref_page_concurrente'):
        fiches.append(('concurrent:' + p['url'], 'page_concurrente', p['url'], p['url'],
                       f"Page concurrente {p['url']} ({p['domaine']}), {p['mots_cles']} mots-clés, trafic estimé {p['trafic']}."
                       + (f" Positions : {', '.join(positions.get(p['url'], [])[:10])}." if positions.get(p['url']) else '')))
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='ref_produit'").fetchone():
        for p in db.execute('SELECT * FROM ref_produit'):
            prix = f"{p['prix_ttc']:.2f} € TTC".replace('.', ',') if p['prix_ttc'] is not None else 'prix non renseigné'
            fiches.append(('produit:' + p['id'], 'produit', p['id'], p['nom'],
                           f"Plateau « {p['nom']} » du catalogue, {prix}, {p['quantite'] or 'quantité non renseignée'}, {p['convives'] or '?'} convives."
                           + (f" Composition : {p['composition']}" if p['composition'] else '')))
    return fiches


def construire_fiches(chemin=None):
    """Reconstruit fiches et plein texte depuis le référentiel. Rend le nombre de fiches par genre et leur empreinte."""
    with cerveau.connecter(chemin or cerveau.BASE) as db:
        db.executescript(SCHEMA);db.execute(TABLE_DECISION)
        fiches = _fiches(db)
        db.executemany('INSERT INTO ref_fiche VALUES(?,?,?,?,?)', fiches)
        db.executemany('INSERT INTO fiche_fts(id, normalise) VALUES(?,?)', [(f[0], normaliser(f[3] + ' ' + f[4])) for f in fiches])
        genres = dict(db.execute('SELECT genre, count(*) FROM ref_fiche GROUP BY genre').fetchall())
    return {'fiches': len(fiches), 'genres': genres, 'empreinte': empreinte_fiches(fiches)}


def empreinte_fiches(fiches):
    return hashlib.sha256(json.dumps(sorted((f[0], f[4]) for f in fiches), ensure_ascii=False).encode()).hexdigest()[:16]


# Plein texte ------------------------------------------------------------------------------------------------------------

def chercher_mots(db, question, limite=30):
    racines = [r for r in dict.fromkeys(normaliser(question).split()) if len(r) > 1]
    if not racines:
        return []
    requete = ' OR '.join('"' + r.replace('"', '') + '"' for r in racines)
    return [r[0] for r in db.execute('SELECT id FROM fiche_fts WHERE fiche_fts MATCH ? ORDER BY bm25(fiche_fts) LIMIT ?', (requete, limite))]


# Vecteurs ---------------------------------------------------------------------------------------------------------------

def _http(url, donnees=None, methode=None, delai=600):
    requete = urllib.request.Request(url, data=json.dumps(donnees).encode() if donnees is not None else None, method=methode or ('POST' if donnees is not None else 'GET'),
                                     headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(requete, timeout=delai) as r:
        return json.loads(r.read() or b'{}')


def plonger(modele, textes, role='document', lot=48):
    """Vecteurs d'une liste de textes par Ollama, avec le préfixe du modèle."""
    prefixe = MODELES[modele][role]
    vecteurs = []
    for i in range(0, len(textes), lot):
        vecteurs += _http(OLLAMA + '/api/embed', {'model': modele, 'input': [prefixe + t for t in textes[i:i + lot]], 'truncate': True})['embeddings']
    return vecteurs


def collection(modele):
    return 'lbt_fiches_' + re.sub(r'[^a-z0-9]+', '_', modele.lower()).strip('_')


def indexer(modele, chemin=None):
    """(Re)construit l'index vectoriel d'un modèle si les fiches ont changé. Rend un résumé ; Qdrant n'est qu'une copie."""
    with cerveau.connecter(chemin or cerveau.BASE) as db:
        fiches = [tuple(r) for r in db.execute('SELECT id, genre, entite, titre, texte FROM ref_fiche ORDER BY id')]
        trace = empreinte_fiches(fiches)
        deja = db.execute('SELECT * FROM ref_index WHERE modele=?', (modele,)).fetchone()
    nom = collection(modele)
    if deja and deja['empreinte'] == trace:
        return {'modele': modele, 'collection': nom, 'etat': 'à jour', 'fiches': len(fiches)}
    debut = datetime.now(timezone.utc)
    vecteurs = plonger(modele, [f[3] + ' — ' + f[4] for f in fiches])
    dimension = len(vecteurs[0])
    try:
        _http(f'{QDRANT}/collections/{nom}', methode='DELETE')
    except urllib.error.HTTPError:
        pass
    _http(f'{QDRANT}/collections/{nom}', {'vectors': {'size': dimension, 'distance': 'Cosine'}}, methode='PUT')
    points = [{'id': str(uuid.uuid5(NAMESPACE, f[0])), 'vector': v, 'payload': {'fiche': f[0], 'genre': f[1], 'entite': f[2]}} for f, v in zip(fiches, vecteurs)]
    for i in range(0, len(points), 256):
        _http(f'{QDRANT}/collections/{nom}/points?wait=true', {'points': points[i:i + 256]}, methode='PUT')
    with cerveau.connecter(chemin or cerveau.BASE) as db:
        db.execute('CREATE TABLE IF NOT EXISTS ref_index(modele TEXT PRIMARY KEY, collection TEXT NOT NULL, fiches INTEGER NOT NULL, empreinte TEXT NOT NULL, dimension INTEGER NOT NULL, construit_le TEXT NOT NULL)')
        db.execute('INSERT OR REPLACE INTO ref_index VALUES(?,?,?,?,?,?)', (modele, nom, len(fiches), trace, dimension, debut.isoformat()))
    return {'modele': modele, 'collection': nom, 'etat': 'construit', 'fiches': len(fiches), 'dimension': dimension,
            'secondes': round((datetime.now(timezone.utc) - debut).total_seconds(), 1)}


def chercher_sens(modele, question, limite=30, vecteur=None):
    vecteur = vecteur or plonger(modele, [question], 'requete')[0]
    reponse = _http(f'{QDRANT}/collections/{collection(modele)}/points/search', {'vector': vecteur, 'limit': limite, 'with_payload': True})
    return [p['payload']['fiche'] for p in reponse.get('result', [])]


# Fusion -----------------------------------------------------------------------------------------------------------------

def fusionner(*classements, k=RRF_K):
    """Reciprocal Rank Fusion : une fiche bien classée par l'une ou l'autre méthode remonte."""
    scores = {}
    for classement in classements:
        for rang, ident in enumerate(classement, 1):
            scores[ident] = scores.get(ident, 0) + 1 / (k + rang)
    return [i for i, _ in sorted(scores.items(), key=lambda x: -x[1])]


def modele_actif(chemin=None):
    with cerveau.connecter(chemin or cerveau.BASE) as db:
        db.execute(TABLE_DECISION)
        choix = decisions(db, 'recherche').get('modele_embeddings')
    return choix[0] if choix else None


def rechercher(question, limite=10, genre=None, modele=None, chemin=None):
    """Recherche hybride : plein texte français + sens, fusionnés. Sans index vectoriel, le plein texte seul répond."""
    modele = modele or modele_actif(chemin)
    with cerveau.connecter(chemin or cerveau.BASE) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='fiche_fts'").fetchone():
            return {'resultats': [], 'methode': 'indisponible', 'modele': None, 'note': 'fiches non construites : lancer ops/importer-cerveau.py'}
        mots = chercher_mots(db, question)
        indexe = modele and db.execute('SELECT 1 FROM ref_index WHERE modele=?', (modele,)).fetchone()
    classements = [mots]
    if indexe:
        try:
            classements.append(chercher_sens(modele, question))
        except (OSError, ValueError, KeyError):
            pass  # Ollama ou Qdrant indisponible : le plein texte suffit, la réponse le dit
    ordre = fusionner(*classements)
    with cerveau.connecter(chemin or cerveau.BASE) as db:
        lignes = {r['id']: dict(r) for r in db.execute(f"SELECT * FROM ref_fiche WHERE id IN ({','.join('?' * len(ordre))})", ordre)} if ordre else {}
    sortie = [lignes[i] for i in ordre if i in lignes and (not genre or lignes[i]['genre'] == genre)][:limite]
    return {'resultats': sortie, 'methode': 'hybride' if len(classements) > 1 else 'plein texte', 'modele': modele if len(classements) > 1 else None}
