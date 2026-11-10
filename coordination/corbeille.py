"""Corbeille de l'agence SEO, comme celle de noctua.

Y entrent : la version d'une page que vous refusez (« refusé »), celle que le relecteur renvoie en correction (« corrigé
par le relecteur »), et la page entière que vous écartez (« Ne pas faire cette page »). Une version refusée ou corrigée
est d'abord analysée (la leçon proposée au rédacteur) ; elle est supprimée 24 heures après. Restaurer une version la
remet dans « À valider », telle quelle. Supprimer sans analyse n'est permis que si le disque passe sous le seuil d'alerte.
"""
from datetime import datetime, timedelta, timezone
import json
import shutil
import uuid

from coordination import agence_seo as a

DELAI = timedelta(hours=24)
SEUIL_DISQUE_GO = 10
MOTIFS = {'refuse': 'Refusé par vous', 'relecteur': 'Corrigé par le relecteur', 'abandonne': 'Écarté (ne pas faire cette page)'}
TABLE = '''CREATE TABLE IF NOT EXISTS agence_corbeille(id TEXT PRIMARY KEY, sujet TEXT NOT NULL, route TEXT NOT NULL, page TEXT NOT NULL,
  motif TEXT NOT NULL, raison TEXT, analyse TEXT NOT NULL, mis_le TEXT NOT NULL);'''


def connecter(chemin=None):
    db = a.connecter(chemin);db.executescript(TABLE)
    return db


def mettre(s, motif, raison=None, analyse='terminee', chemin=None):
    """Une version de page entre dans la corbeille. Sans page écrite, rien à garder."""
    if not s.get('page'):
        return None
    ident = uuid.uuid4().hex[:12]
    with connecter(chemin) as db:
        db.execute('INSERT INTO agence_corbeille(id, sujet, route, page, motif, raison, analyse, mis_le) VALUES(?,?,?,?,?,?,?,?)',
                   (ident, s['id'], s['route'], s['page'], motif, raison, analyse, a.maintenant()))
    return ident


def elements(chemin=None):
    with connecter(chemin) as db:
        lignes = [dict(r) for r in db.execute('SELECT * FROM agence_corbeille ORDER BY mis_le DESC')]
        statuts = dict(db.execute('SELECT id, statut FROM agence_sujet').fetchall())
    for e in lignes:
        page = json.loads(e['page'])
        e['h1'], e['chapo'], e['libelle'] = page.get('h1') or e['route'], page.get('chapo') or '', MOTIFS.get(e['motif'], e['motif'])
        e['suppression'] = None if e['analyse'] == 'en_attente' else (datetime.fromisoformat(e['mis_le']) + DELAI).isoformat()
        e['statut_sujet'] = statuts.get(e['sujet'])
        e['restaurable'] = e['statut_sujet'] not in (None, 'valide')
    return lignes


def nombre(chemin=None):
    try:
        with connecter(chemin) as db:
            return db.execute('SELECT count(*) FROM agence_corbeille').fetchone()[0]
    except Exception:
        return 0


def restaurer(ident, chemin=None):
    """La version revient dans « À valider », telle quelle ; la version en cours, s'il y en a une autre, prend sa place
    dans la corbeille. Impossible pendant le passage d'un agent sur cette page, ou si la page est déjà validée."""
    with connecter(chemin) as db:
        e = db.execute('SELECT * FROM agence_corbeille WHERE id=?', (ident,)).fetchone()
        if not e:
            raise ValueError('Cet élément n’est plus dans la corbeille.')
        e = dict(e)
        if db.execute("SELECT 1 FROM agence_etape WHERE sujet=? AND statut='en_cours'", (e['sujet'],)).fetchone():
            raise ValueError('Un agent travaille sur cette page : réessayez dans quelques minutes.')
    s = a.sujet(e['sujet'], chemin)
    if s['statut'] == 'valide':
        raise ValueError('Cette page est déjà validée : rien à restaurer.')
    if s['page'] and s['page'] != e['page'] and s['statut'] not in ('a_reprendre', 'a_corriger', 'abandonne'):
        mettre(s, 'abandonne', 'remplacée par la version restaurée', 'non_requise', chemin)
    a._maj(s['id'], chemin, page=e['page'], statut='a_valider', interaction_id=None, remarque=None)
    with connecter(chemin) as db:
        db.execute('DELETE FROM agence_corbeille WHERE id=?', (ident,))
    return s['id']


def disque_go():
    return shutil.disk_usage(a.ROOT).free / 1073741824


def supprimer(ident, chemin=None, libre_go=None):
    """Suppression définitive avant le délai : seulement une version déjà analysée, ou, sans analyse, si le disque est presque plein."""
    with connecter(chemin) as db:
        e = db.execute('SELECT analyse FROM agence_corbeille WHERE id=?', (ident,)).fetchone()
        if not e:
            raise ValueError('Cet élément n’est plus dans la corbeille.')
        if e['analyse'] == 'en_attente' and (libre_go if libre_go is not None else disque_go()) >= SEUIL_DISQUE_GO:
            raise ValueError('Suppression sans analyse possible seulement quand le disque passe sous le seuil d’alerte.')
        db.execute('DELETE FROM agence_corbeille WHERE id=?', (ident,))


def purger(instant=None, chemin=None):
    """Appelé par le battement : les versions analysées (ou sans analyse requise) depuis plus de 24 heures sont supprimées."""
    limite = ((instant or datetime.now(timezone.utc)) - DELAI).isoformat()
    with connecter(chemin) as db:
        return db.execute("DELETE FROM agence_corbeille WHERE analyse IN ('terminee', 'non_requise') AND mis_le <= ?", (limite,)).rowcount
