"""L'état du projet en un écran, sans modèle et sans rien modifier : `./atelier etat`, et l'outil `etat` du serveur MCP du cerveau.

But : reprendre une session sans relire les dépôts ni la documentation. On y trouve les dépôts (branche, modifications,
dernier commit), les services (ports ouverts), le cerveau SEO (pages au lancement, balises décidées, décisions, rédaction
par Nina, Search Console), le plan exporté vers le site (à jour ou non) et la ligne « Suite » du document de reprise.
"""
from datetime import datetime, timezone
import json
from pathlib import Path
import socket
import subprocess

from coordination import cerveau, plan_site

ROOT = Path(__file__).resolve().parents[1]
SITE = Path.home() / 'Documents/la-belle-table-site'
SERVICES = [('Paperclip', 3100), ('n8n', 5678), ('Qdrant', 6333), ('Phoenix', 6006), ('Ollama', 11434), ('RAG hérité', 8008), ('Portail', 8012)]


def _git(depot):
    if not (depot / '.git').exists():
        return None
    lancer = lambda *a: subprocess.run(['git', '-C', str(depot), *a], capture_output=True, text=True, timeout=10).stdout.strip()
    return {'chemin': str(depot), 'branche': lancer('branch', '--show-current'), 'modifications': len([l for l in lancer('status', '--short').splitlines() if l]),
            'dernier_commit': lancer('log', '-1', '--format=%h %cs %s')}


def _ouvert(port):
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex(('127.0.0.1', port)) == 0


def _une(db, requete, *parametres, defaut=None):
    try:
        r = db.execute(requete, parametres).fetchone()
        return r[0] if r else defaut
    except Exception:  # table absente : la partie correspondante n'a pas encore servi
        return defaut


def cerveau_seo(chemin=None, plan_fichier=None):
    chemin = chemin or cerveau.BASE
    if not Path(chemin).is_file():
        return {'erreur': 'cerveau absent : lancer ops/importer-cerveau.py'}
    plan = plan_site.export(chemin)
    lancement = [p for p in plan['pages'] if p['au_lancement']]
    with cerveau.connecter(chemin) as db:
        decisions = {r[0]: r[1] for r in db.execute('SELECT genre, count(*) FROM decision GROUP BY genre ORDER BY genre')}
        derniere_decision = _une(db, 'SELECT max(decide_le) FROM decision')
        redaction = {r[0]: r[1] for r in db.execute('SELECT statut, count(*) FROM redaction_page GROUP BY statut')} if _une(db, "SELECT 1 FROM sqlite_master WHERE name='redaction_page'") else {}
        lot = _une(db, "SELECT statut || ' le ' || substr(debut, 1, 16) FROM redaction_lot ORDER BY debut DESC LIMIT 1")
        tokens = sum((json.loads(u).get('input_tokens') or 0) + (json.loads(u).get('output_tokens') or 0) for (u,) in db.execute('SELECT usage FROM redaction_lot WHERE usage IS NOT NULL')) if lot else 0
        nina = {'questions': _une(db, 'SELECT count(*) FROM nina_echange', defaut=0), 'derniere': _une(db, 'SELECT substr(max(debut), 1, 10) FROM nina_echange')}
        gsc = {'lignes': _une(db, 'SELECT count(*) FROM gsc_ligne', defaut=0), 'du': _une(db, 'SELECT min(date) FROM gsc_ligne'), 'au': _une(db, 'SELECT max(date) FROM gsc_ligne')}
        anomalies = _une(db, 'SELECT count(*) FROM ref_anomalie', defaut=0)
        produits = _une(db, 'SELECT count(*) FROM ref_produit', defaut=0) if _une(db, "SELECT 1 FROM sqlite_master WHERE name='ref_produit'") else 0
    fichier = Path(plan_fichier or plan_site.SORTIE)
    exporte = None
    if fichier.is_file():
        p = json.loads(fichier.read_text())
        a_jour = all(({k: x.get(k) for k in ('route', 'titre', 'h1', 'title', 'description', 'contenu')} in [{k: y.get(k) for k in ('route', 'titre', 'h1', 'title', 'description', 'contenu')} for y in p['pages']]) for x in lancement) and p.get('produits', []) == plan.get('produits', [])
        exporte = {'genere_le': p.get('genere_le'), 'a_jour': a_jour}
    return {'pages_au_lancement': len(lancement), 'avec_h1': sum(1 for p in lancement if p['h1']), 'avec_title': sum(1 for p in lancement if p['title']),
            'avec_description': sum(1 for p in lancement if p['description']), 'decisions': decisions, 'derniere_decision': derniere_decision, 'anomalies': anomalies, 'produits': produits,
            'redaction': {**redaction, 'dernier_lot': lot, 'tokens': tokens}, 'nina': nina, 'search_console': gsc, 'plan_exporte': exporte}


def suite():
    """La ligne « Suite » du document de reprise : le prochain pas convenu."""
    doc = ROOT / 'docs/REPRISE_DEVELOPPEMENT.md'
    for ligne in doc.read_text().splitlines() if doc.is_file() else []:
        if ligne.startswith('- **Suite :**'):
            return ligne[len('- **Suite :**'):].strip()
    return None


def etat():
    return {'le': datetime.now(timezone.utc).isoformat(timespec='seconds'), 'depots': [d for d in (_git(ROOT), _git(SITE)) if d],
            'services': {nom: _ouvert(port) for nom, port in SERVICES}, 'cerveau': cerveau_seo(), 'suite': suite()}


def texte(e):
    """L'état lisible en un écran."""
    lignes = ["État de L'Atelier et du site de La Belle Table", '']
    for d in e['depots']:
        lignes.append(f"Dépôt {Path(d['chemin']).name} : branche {d['branche']}, {d['modifications']} fichier(s) modifié(s) · {d['dernier_commit']}")
    lignes.append('Services : ' + ', '.join(f"{n} {'✓' if ok else '✗'}" for n, ok in e['services'].items()))
    c = e['cerveau']
    if 'erreur' in c:
        lignes.append('Cerveau SEO : ' + c['erreur'])
    else:
        n = c['pages_au_lancement'];r = c['redaction']
        lignes += ['', f"Cerveau SEO : {n} pages au lancement · H1 {c['avec_h1']}/{n} · title {c['avec_title']}/{n} · description {c['avec_description']}/{n}",
                   '  Décisions : ' + ', '.join(f'{g} {k}' for g, k in c['decisions'].items()) + f" (dernière le {c['derniere_decision']})" + (f" · {c['anomalies']} anomalie(s)" if c['anomalies'] else ''),
                   f"  Rédaction par Nina : {r.get('propose', 0)} à relire, {r.get('a_reprendre', 0)} refusées, {r.get('valide', 0)} validées · dernier lot {r['dernier_lot'] or 'aucun'} · {r['tokens']} tokens",
                   f"  Nina : {c['nina']['questions']} questions posées dans l'Atelier (dernière le {c['nina']['derniere']}) · Search Console : {c['search_console']['lignes']} lignes du {c['search_console']['du']} au {c['search_console']['au']}"]
        lignes.append(f"  Catalogue : {c['produits']} plateaux" if c.get('produits') else '  Catalogue : absent')
        p = c['plan_exporte']
        lignes.append('  Plan du site : ' + ('jamais exporté' if not p else f"exporté le {p['genere_le'][:16]}, " + ('à jour' if p['a_jour'] else 'en retard sur le cerveau : réexporter')))
    if e['suite']:
        lignes += ['', 'Suite : ' + e['suite']]
    return '\n'.join(lignes)
