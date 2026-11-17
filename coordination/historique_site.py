"""Historique du site de La Belle Table : chaque décision du cerveau gardée avec son avant et son après (demande de
l'utilisateur du 17 novembre 2026 : traçabilité, et revenir en arrière si besoin).

Jusque-là, une décision (un texte, une balise, une publication, un plateau…) remplaçait la précédente : seules les
sauvegardes ponctuelles du cerveau en gardaient trace. Désormais la base elle-même consigne chaque changement, par des
déclencheurs SQLite sur la table `decision` : aucun chemin d'écriture (éditeur, agence SEO, validations, scripts) n'y échappe.

- `liste` : les changements lisibles (page, champ, origine, avant/après mot à mot), du plus récent au plus ancien ;
- `retablir` : remet un champ dans l'état d'avant un changement ; c'est une nouvelle décision, elle aussi consignée,
  appliquée comme un enregistrement de l'éditeur (reconstruction et plan du site) ; rien n'est jamais effacé ;
- `reconstituer` : retrouve le passé dans les sauvegardes `lbt.avant-*.sqlite` (dates au jour près), une seule fois.
"""
from datetime import datetime
import json
from pathlib import Path
import sqlite3

from coordination import cerveau

SCHEMA = """
CREATE TABLE IF NOT EXISTS decision_historique(id INTEGER PRIMARY KEY, genre TEXT NOT NULL, cle TEXT NOT NULL, avant TEXT, apres TEXT,
  le TEXT NOT NULL, note TEXT NOT NULL DEFAULT '', origine TEXT NOT NULL DEFAULT 'direct');
CREATE INDEX IF NOT EXISTS decision_historique_cle ON decision_historique(genre, cle, id);
CREATE TRIGGER IF NOT EXISTS decision_historique_ajout AFTER INSERT ON decision BEGIN
  INSERT INTO decision_historique(genre, cle, avant, apres, le, note) VALUES(new.genre, new.cle, NULL, new.valeur, strftime('%Y-%m-%dT%H:%M:%S', 'now', 'localtime'), new.note);
END;
CREATE TRIGGER IF NOT EXISTS decision_historique_modif AFTER UPDATE ON decision WHEN old.valeur IS NOT new.valeur BEGIN
  INSERT INTO decision_historique(genre, cle, avant, apres, le, note) VALUES(new.genre, new.cle, old.valeur, new.valeur, strftime('%Y-%m-%dT%H:%M:%S', 'now', 'localtime'), new.note);
END;
CREATE TRIGGER IF NOT EXISTS decision_historique_retrait AFTER DELETE ON decision BEGIN
  INSERT INTO decision_historique(genre, cle, avant, apres, le, note) VALUES(old.genre, old.cle, old.valeur, NULL, strftime('%Y-%m-%dT%H:%M:%S', 'now', 'localtime'), 'Décision retirée.');
END;
"""

# Ce que chaque genre de décision change, en mots de l'éditeur. Les genres absents gardent leur nom technique.
CHAMPS = {'titre': 'Nom dans le menu', 'h1': 'Titre de la page (H1)', 'title': 'Titre dans Google', 'description': 'Description dans Google',
          'contenu': 'Textes de la page', 'publication': 'Publication', 'fusion': 'Fusion avec une autre page', 'creation': 'Création de la page',
          'page_ajoutee': 'Page ajoutée au plan', 'produit': 'Plateau', 'photo_produit': 'Photo du plateau', 'fiches_produit': 'Fiches produit',
          'redirection': 'Redirection', 'consigne': 'Consigne', 'regle': 'Règle', 'variante': 'Variante de recherche', 'recherche': 'Recherche',
          'titre_page': 'Nom de la page'}
FAMILLES = {'textes': ('contenu',), 'balises': ('h1', 'title', 'description', 'titre'), 'publication': ('publication', 'fusion', 'creation', 'page_ajoutee'),
            'plateaux': ('produit', 'photo_produit', 'fiches_produit')}
PUBLICATION = {'lancement': 'Publiée', 'plus_tard': 'Masquée'}
CHAMPS_PRODUIT = {'nom': 'Nom', 'prix_ttc': 'Prix TTC', 'quantite': 'Quantité', 'convives': 'Convives', 'composition': 'Composition', 'en_ligne': 'En vente',
                  'photo': 'Photo'}


def assurer(db):
    """Crée la table et les déclencheurs s'ils manquent (appelé avant toute écriture de décision)."""
    db.execute("CREATE TABLE IF NOT EXISTS decision(id INTEGER PRIMARY KEY, genre TEXT NOT NULL, cle TEXT NOT NULL, valeur TEXT NOT NULL, "
               "decide_le TEXT NOT NULL, note TEXT NOT NULL DEFAULT '', UNIQUE(genre, cle))")
    db.executescript(SCHEMA)


def _json(valeur):
    if valeur is None:
        return None
    try:
        return json.loads(valeur)
    except (TypeError, ValueError):
        return valeur


def _texte(valeur):
    """Une valeur simple en texte lisible."""
    if valeur is None:
        return ''
    if isinstance(valeur, bool):
        return 'oui' if valeur else 'non'
    if isinstance(valeur, (dict, list)):
        return json.dumps(valeur, ensure_ascii=False)
    return str(valeur)


def _contenu_en_champs(v):
    """Le contenu d'une page (chapô, textes, questions) en champs nommés, comme dans l'éditeur."""
    v = v if isinstance(v, dict) else {}
    champs = {'Chapô': v.get('chapo') or ''}
    for t in v.get('textes') or []:
        champs[f"Texte « {t.get('titre') or 'sans titre'} »"] = t.get('texte') or ''
    faq = '\n\n'.join(f"Q : {q.get('question', '')}\nR : {q.get('reponse', '')}" for q in v.get('faq') or [])
    champs['Questions fréquentes'] = faq
    return champs


def details(genre, avant, apres):
    """Ce qui a changé, champ par champ : [{'champ', 'gauche', 'droite'}] en HTML (retrait barré, ajout surligné)."""
    from coordination.site_pilotage import ecart
    a, b = _json(avant), _json(apres)
    if genre == 'contenu':
        ca, cb = _contenu_en_champs(a), _contenu_en_champs(b)
        return [{'champ': k, **dict(zip(('gauche', 'droite'), ecart(ca.get(k, ''), cb.get(k, ''))))} for k in dict.fromkeys([*ca, *cb]) if ca.get(k, '') != cb.get(k, '')]
    if genre == 'publication':
        return [{'champ': 'État', 'gauche': PUBLICATION.get(a, _texte(a)) if a is not None else 'Selon le plan', 'droite': PUBLICATION.get(b, _texte(b)) if b is not None else 'Selon le plan'}]
    if isinstance(a, dict) or isinstance(b, dict):
        a, b = a if isinstance(a, dict) else {}, b if isinstance(b, dict) else {}
        lignes = []
        for k in dict.fromkeys([*a, *b]):
            if a.get(k) != b.get(k):
                g, d = ecart(_texte(a.get(k)), _texte(b.get(k)))
                lignes.append({'champ': CHAMPS_PRODUIT.get(k, k), 'gauche': g, 'droite': d})
        return lignes
    g, d = ecart(_texte(a), _texte(b))
    return [{'champ': CHAMPS.get(genre, genre), 'gauche': g, 'droite': d}]


def _noms(db):
    """Nom lisible d'une clé : titre de la page (ou nom du plateau)."""
    noms = {}
    try:
        noms.update({r[0]: r[1] for r in db.execute('SELECT route, titre FROM ref_page')})
        noms.update({r[0]: r[1] for r in db.execute('SELECT id, nom FROM ref_produit')})
    except sqlite3.OperationalError:
        pass
    return noms


def liste(route=None, famille=None, limite=150, chemin=None):
    """Les changements, du plus récent au plus ancien, groupés par jour : [(jour, [changement…])], et le nombre total."""
    with cerveau.connecter(chemin or cerveau.BASE) as db:
        assurer(db)
        ou, params = [], []
        if route:
            ou.append('cle = ?');params.append(route)
        if famille in FAMILLES:
            ou.append(f"genre IN ({','.join('?' * len(FAMILLES[famille]))})");params += FAMILLES[famille]
        filtre = (' WHERE ' + ' AND '.join(ou)) if ou else ''
        total = db.execute('SELECT count(*) FROM decision_historique' + filtre, params).fetchone()[0]
        lignes = [dict(r) for r in db.execute(f'SELECT * FROM decision_historique{filtre} ORDER BY le DESC, id DESC LIMIT ?', (*params, limite))]
        # Pour chaque champ, le dernier changement : c'est l'état actuel ; un retour sur un changement plus ancien défait aussi les suivants.
        derniers = {(r[0], r[1]): r[2] for r in db.execute('SELECT genre, cle, max(id) FROM decision_historique GROUP BY genre, cle')}
        noms = _noms(db)
    jours = {}
    for r in lignes:
        r['nom'] = noms.get(r['cle'], r['cle'])
        r['page'] = r['cle'] if r['cle'].startswith('/') else None
        r['champ'] = CHAMPS.get(r['genre'], r['genre'])
        r['action'] = 'Création' if r['avant'] is None else ('Retrait' if r['apres'] is None else 'Modification')
        r['details'] = details(r['genre'], r['avant'], r['apres'])
        r['suivants'] = derniers.get((r['genre'], r['cle'])) != r['id']
        r['heure'] = r['le'][11:16] if len(r['le']) > 10 and r['origine'] != 'reconstitution' else ''
        jours.setdefault(r['le'][:10], []).append(r)
    return [(jour_lisible(j), l) for j, l in jours.items()], total


JOURS = ('lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi', 'dimanche')
MOIS = ('janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre')


def jour_lisible(jour):
    """« 2026-11-17 » → « mardi 17 novembre 2026 »."""
    try:
        d = datetime.strptime(jour, '%Y-%m-%d')
    except ValueError:
        return jour
    return f"{JOURS[d.weekday()]} {d.day} {MOIS[d.month - 1]} {d.year}"


def pages_concernees(chemin=None):
    """Les pages qui ont un historique, pour le filtre : [(route, nom)]."""
    with cerveau.connecter(chemin or cerveau.BASE) as db:
        assurer(db)
        routes = [r[0] for r in db.execute("SELECT DISTINCT cle FROM decision_historique WHERE cle LIKE '/%' ORDER BY cle")]
        noms = _noms(db)
    return [(r, noms.get(r, r)) for r in routes]


def retablir(ident, chemin=None, reconstruire=True):
    """Remet le champ d'un changement dans son état d'avant (sans la décision s'il n'y en avait pas), puis applique."""
    from coordination import referentiel, site_pilotage
    base = chemin or cerveau.BASE
    with cerveau.connecter(base) as db:
        assurer(db)
        h = db.execute('SELECT * FROM decision_historique WHERE id=?', (ident,)).fetchone()
    if not h:
        raise ValueError('Changement introuvable dans l’historique.')
    quand = h['le'][:10] if h['origine'] == 'reconstitution' else h['le'].replace('T', ' à ')[:19]
    note = f"Rétabli depuis l'historique le {datetime.now():%Y-%m-%d} : état d'avant le changement du {quand}."
    if h['avant'] is None:
        referentiel.retirer_decision(h['genre'], h['cle'], base)
        with cerveau.connecter(base) as db:  # le déclencheur de retrait ne connaît pas la raison : on la donne
            db.execute('UPDATE decision_historique SET note=? WHERE id=(SELECT max(id) FROM decision_historique WHERE genre=? AND cle=?)', (note, h['genre'], h['cle']))
    else:
        referentiel.decider(h['genre'], h['cle'], json.loads(h['avant']), note, base)
    if reconstruire:
        site_pilotage.reconstruire(chemin)
    return {'genre': h['genre'], 'cle': h['cle']}


def sauvegardes(dossier=None):
    """Les sauvegardes du cerveau (lbt.avant-*.sqlite), de la plus ancienne à la plus récente."""
    dossier = Path(dossier or cerveau.BASE.parent)
    return sorted(dossier.glob('lbt.avant-*.sqlite'), key=lambda f: f.stat().st_mtime)


def reconstituer(chemin=None, fichiers=None):
    """Retrouve les changements passés en comparant les sauvegardes successives puis la base actuelle ; une seule fois.
    Plusieurs changements d'un même champ entre deux sauvegardes n'en font qu'un ; la date est celle de la décision."""
    base = Path(chemin or cerveau.BASE)
    with cerveau.connecter(base) as db:
        assurer(db)
        if db.execute("SELECT 1 FROM decision_historique WHERE origine='reconstitution' LIMIT 1").fetchone():
            return 0
        actuel = {(r['genre'], r['cle']): (r['valeur'], r['decide_le'], r['note']) for r in db.execute('SELECT genre, cle, valeur, decide_le, note FROM decision')}
        debut_direct = db.execute("SELECT min(le) FROM decision_historique WHERE origine='direct'").fetchone()[0]
    etats = []
    for f in (fichiers if fichiers is not None else sauvegardes(base.parent)):
        with sqlite3.connect(f'file:{f}?mode=ro', uri=True) as s:
            try:
                etats.append({(g, c): (v, d, n) for g, c, v, d, n in s.execute('SELECT genre, cle, valeur, decide_le, note FROM decision')})
            except sqlite3.OperationalError:
                continue
    etats.append(actuel)
    lignes, precedent = [], {}
    for etat in etats:
        for k in dict.fromkeys([*precedent, *etat]):
            a, b = precedent.get(k), etat.get(k)
            if (a and a[0]) == (b and b[0]):
                continue
            le = (b or a)[1] if b else a[1]
            lignes.append((k[0], k[1], a[0] if a else None, b[0] if b else None, le, b[2] if b else 'Décision retirée.'))
        precedent = etat
    # Les changements déjà consignés par les déclencheurs ne sont pas recopiés : la reconstitution s'arrête avant eux.
    if debut_direct:
        lignes = [l for l in lignes if l[4] < debut_direct]
    with cerveau.connecter(base) as db:
        db.executemany("INSERT INTO decision_historique(genre, cle, avant, apres, le, note, origine) VALUES(?,?,?,?,?,?,'reconstitution')",
                       sorted(lignes, key=lambda l: l[4]))
    return len(lignes)
