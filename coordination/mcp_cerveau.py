"""Serveur MCP du cerveau SEO, en lecture seule : les outils de Nina, donnés directement à Claude Code.

But : construire le site (dépôt la-belle-table-site) ou reprendre une session en interrogeant le cerveau, au lieu de relire
seo/plan.json, les exports ou la documentation. Mêmes outils et mêmes réponses que Nina, plus l'état du projet, les décisions
de l'utilisateur et la rédaction en cours.

Lecture seule par construction : la base est ouverte en `mode=ro` (SQLite refuse toute écriture) et seules des fonctions
de lecture sont exposées. Transport stdio, JSON-RPC 2.0 une ligne par message, sans dépendance : le protocole MCP n'utilise
ici que `initialize`, `tools/list`, `tools/call` et `ping`. Aucun modèle n'est appelé (la recherche par sens interroge
Ollama et Qdrant en local). Enregistrement : `claude mcp add --scope user cerveau-lbt -- <python> ops/mcp-cerveau.py`.
"""
import inspect
import json
import sqlite3
import sys

from coordination import cerveau, etat as etat_projet, outils_seo as o

VERSION = '2025-06-18'
MAX_TEXTE = 60000


def lecture_seule(chemin=None):
    db = sqlite3.connect(f'file:{chemin or cerveau.BASE}?mode=ro', uri=True, timeout=10);db.row_factory = sqlite3.Row
    return db


def decisions_utilisateur(genre=None):
    """Toutes vos décisions (redirections, consignes, title, H1, publication…), avec leur date et leur note."""
    with cerveau.connecter() as db:
        lignes = db.execute('SELECT genre, cle, valeur, decide_le, note FROM decision' + (' WHERE genre=?' if genre else '') + ' ORDER BY genre, cle', (genre,) if genre else ())
        return [{**dict(r), 'valeur': json.loads(r['valeur'])} for r in lignes]


def redaction(statut=None):
    """Les propositions de Nina pour les balises des pages : statut (propose, a_reprendre, valide), H1, title, description, remarque."""
    with cerveau.connecter() as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='redaction_page'").fetchone():
            return []
        lignes = db.execute('SELECT route, statut, h1, title, description, pourquoi, remarque, validee, propose_le, decide_le FROM redaction_page'
                            + (' WHERE statut=?' if statut else '') + ' ORDER BY statut, route', (statut,) if statut else ())
        return [{**dict(r), 'validee': json.loads(r['validee']) if r['validee'] else None} for r in lignes]


def etat():
    """L'état du projet en un écran : dépôts, services, cerveau (balises décidées, rédaction, Search Console), plan exporté, suite convenue."""
    e = etat_projet.etat()
    return {'texte': etat_projet.texte(e), 'detail': e}


OUTILS = {**o.OUTILS,
          'etat': (etat, etat.__doc__), 'decisions_utilisateur': (decisions_utilisateur, decisions_utilisateur.__doc__), 'redaction': (redaction, redaction.__doc__)}


def schema(fonction):
    """Le schéma d'entrée d'un outil, tiré de sa signature (le chemin de la base reste interne)."""
    proprietes, requis = {}, []
    for nom, p in inspect.signature(fonction).parameters.items():
        if nom == 'chemin':
            continue
        if p.default is inspect.Parameter.empty:
            requis.append(nom);proprietes[nom] = {'type': 'string'}
        else:
            genre = {bool: 'boolean', int: 'integer', float: 'number'}.get(type(p.default), 'string')
            proprietes[nom] = {'type': genre, **({'default': p.default} if p.default is not None else {})}
    return {'type': 'object', 'properties': proprietes, 'required': requis, 'additionalProperties': False}


def appeler(nom, arguments):
    if nom not in OUTILS:
        raise ValueError(f'outil inconnu : {nom}')
    texte = json.dumps(OUTILS[nom][0](**(arguments or {})), ensure_ascii=False, default=str)
    if len(texte) > MAX_TEXTE:
        texte = texte[:MAX_TEXTE] + f' …[tronqué à {MAX_TEXTE} caractères sur {len(texte)} : filtrer davantage (silo, porte, phase, limite…)]'
    return texte


def repondre(message):
    """Une réponse JSON-RPC, ou None pour une notification."""
    methode, ident, params = message.get('method'), message.get('id'), message.get('params') or {}
    if ident is None:
        return None
    try:
        if methode == 'initialize':
            resultat = {'protocolVersion': params.get('protocolVersion') or VERSION, 'capabilities': {'tools': {}},
                        'serverInfo': {'name': 'cerveau-lbt', 'version': '1.0'},
                        'instructions': "Cerveau SEO de La Belle Table, en lecture seule. Commencer par `etat` ; `plan_page` donne tout sur une page ; "
                                        "`decisions_utilisateur` font foi ; `rechercher` pour une formulation approximative."}
        elif methode == 'tools/list':
            resultat = {'tools': [{'name': nom, 'description': (desc or '').strip(), 'inputSchema': schema(f)} for nom, (f, desc) in OUTILS.items()]}
        elif methode == 'tools/call':
            try:
                resultat = {'content': [{'type': 'text', 'text': appeler(params.get('name'), params.get('arguments'))}], 'isError': False}
            except Exception as exc:  # l'erreur d'un outil reste une réponse lisible, pas une panne du serveur
                resultat = {'content': [{'type': 'text', 'text': f'{type(exc).__name__} : {exc}'}], 'isError': True}
        elif methode == 'ping':
            resultat = {}
        else:
            return {'jsonrpc': '2.0', 'id': ident, 'error': {'code': -32601, 'message': f'méthode inconnue : {methode}'}}
    except Exception as exc:
        return {'jsonrpc': '2.0', 'id': ident, 'error': {'code': -32603, 'message': f'{type(exc).__name__} : {exc}'}}
    return {'jsonrpc': '2.0', 'id': ident, 'result': resultat}


def servir(entree=sys.stdin, sortie=sys.stdout):
    cerveau.connecter = lecture_seule  # toutes les lectures (outils de Nina, état) passent en lecture seule
    for ligne in entree:
        if not ligne.strip():
            continue
        try:
            message = json.loads(ligne)
        except ValueError:
            reponse = {'jsonrpc': '2.0', 'id': None, 'error': {'code': -32700, 'message': 'JSON illisible'}}
        else:
            reponse = repondre(message) if isinstance(message, dict) else {'jsonrpc': '2.0', 'id': None, 'error': {'code': -32600, 'message': 'requête invalide'}}
        if reponse is not None:
            sortie.write(json.dumps(reponse, ensure_ascii=False) + '\n');sortie.flush()
