"""Contenu publié du site de La Belle Table dans Supabase (schéma `web` de « la table web », base de l'ERP).

L'Atelier reste la source : le cerveau SEO et les décisions de l'utilisateur produisent le plan (plan_site.export) ;
`pousser` le remplace en entier dans `web`, en une transaction (la compilation du site lit l'ancien contenu ou le
nouveau, jamais un mélange) ; `lire` rend la même forme que seo/plan.json. Rien ici ne touche aux schémas de l'ERP.
Tables : infra/supabase/migrations/20261123120000_web_site.sql. Accès : .env.supabase (hors Git),
SUPABASE_WEB_ECRITURE_URL pour l'Atelier, SUPABASE_WEB_LECTURE_URL pour la compilation.
"""
from pathlib import Path

ENV = Path(__file__).resolve().parents[1] / '.env.supabase'

COLONNES = {
    'pages': ('route', 'titre', 'gabarit', 'parent', 'silo', 'mot_cle', 'h1', 'title', 'description', 'bouton', 'ancienne_route',
              'niveau', 'porte', 'phase', 'optionnelle', 'publication', 'au_lancement', 'contenu'),
    'liens': ('depart', 'arrivee', 'ancre', 'emplacement', 'portee'),
    'redirections': ('ancienne', 'nouvelle', 'decide_le', 'destination_construite'),
    'gabarits': ('nom', 'pages', 'blocs'),
    'regles': ('section', 'texte'),
    'produits': ('id', 'nom', 'prix_ttc', 'quantite', 'convives', 'format', 'composition', 'photo'),
}
# Ordre de lecture : celui de l'export, gardé dans la colonne `ordre` (les redirections sont déjà triées par adresse).
TRI = {'redirections': 'ancienne'}


def adresse(nom='SUPABASE_WEB_ECRITURE_URL', env=None):
    """Chaîne de connexion lue dans .env.supabase, jamais affichée ni journalisée."""
    for ligne in Path(env or ENV).read_text().splitlines():
        cle, _, valeur = ligne.partition('=')
        if cle.strip() == nom and valeur.strip():
            return valeur.strip()
    raise KeyError(f'{nom} absent de {Path(env or ENV).name}')


def _connecter(dsn):
    import psycopg  # importé à l'usage : l'Atelier tourne sans Supabase
    return psycopg.connect(dsn, connect_timeout=15)


def pousser(plan, dsn):
    """Remplace tout le contenu de `web` par ce plan et note la publication ; rend son décompte."""
    from psycopg.types.json import Json, Jsonb
    resume = {t: len(plan.get(t) or []) for t in COLONNES}
    resume['au_lancement'] = sum(1 for p in plan.get('pages') or [] if p.get('au_lancement'))
    with _connecter(dsn) as cx, cx.cursor() as cur:
        cur.execute('lock table web.pages, web.liens, web.redirections, web.gabarits, web.regles, web.produits in exclusive mode')
        for table, colonnes in COLONNES.items():
            cur.execute(f'delete from web.{table}')
            avec_ordre = table not in TRI
            noms = colonnes + (('ordre',) if avec_ordre else ())
            if table == 'regles':
                noms = ('ordre', 'section', 'texte')
            requete = f"insert into web.{table} ({', '.join(noms)}) values ({', '.join(['%s'] * len(noms))})"
            lignes = []
            for i, ligne in enumerate(plan.get(table) or []):
                valeurs = [Json(ligne[c]) if c == 'contenu' and ligne.get(c) is not None else ligne.get(c) for c in colonnes]
                lignes.append(([i] + valeurs) if table == 'regles' else (valeurs + [i] if avec_ordre else valeurs))
            cur.executemany(requete, lignes)
        cur.execute('insert into web.publications (genere_le, source, resume) values (%s, %s, %s)',
                    (plan.get('genere_le'), plan.get('source'), Jsonb(resume)))
    return resume


def lire(dsn):
    """Le contenu publié, sous la forme de seo/plan.json (ce que la compilation du site attend)."""
    from psycopg.rows import dict_row
    plan = {}
    with _connecter(dsn) as cx, cx.cursor(row_factory=dict_row) as cur:
        cur.execute('set transaction read only')
        cur.execute("set local timezone to 'UTC'")
        cur.execute('select genere_le, source from web.publications order by id desc limit 1')
        derniere = cur.fetchone() or {}
        plan['genere_le'] = derniere['genere_le'].isoformat(timespec='seconds') if derniere.get('genere_le') else None
        plan['source'] = derniere.get('source')
        for table, colonnes in COLONNES.items():
            cur.execute(f"select {', '.join(colonnes)} from web.{table} order by {TRI.get(table, 'ordre')}")
            lignes = cur.fetchall()
            if table == 'pages':
                lignes = [{c: v for c, v in l.items() if c != 'contenu' or v is not None} for l in lignes]
            if table == 'produits':
                lignes = [{**l, 'prix_ttc': float(l['prix_ttc']) if l['prix_ttc'] is not None else None} for l in lignes]
            plan[table] = lignes
    return plan
