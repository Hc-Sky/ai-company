"""Phase 5, partie 2 : le plan du nouveau site, exporté pour sa construction (Astro, dépôt la-belle-table-site).

Une lecture du cerveau, sans modèle : pages à construire (gabarit, mot-clé, H1, bouton, porte, phase), maillage interne
de l'architecture, redirections décidées et à décider, gabarits et règles. Les volumes Semrush ne sortent pas du cerveau :
le site n'en a pas besoin. Le fichier produit est une source pour le site, jamais une décision : il se régénère.
"""
from datetime import datetime, timezone
import json
import os
from pathlib import Path

from coordination import cerveau, outils_seo

SORTIE = Path.home() / 'Documents/la-belle-table-site/seo/plan.json'

CHAMPS = ('route', 'titre', 'gabarit', 'parent', 'silo', 'mot_cle', 'h1', 'title', 'description', 'bouton', 'ancienne_route')


def _herite(pages, route, champ):
    """La valeur du champ sur la page, sinon sur le premier parent qui la porte."""
    vues = set()
    while route and route not in vues:
        vues.add(route);p = pages.get(route)
        if not p:
            return None
        if p[champ]:
            return p[champ]
        route = p['parent']
    return None


def export(chemin=None):
    with cerveau.connecter(chemin or cerveau.BASE) as db:
        lignes = {r['route']: dict(r) for r in db.execute("SELECT * FROM ref_page WHERE statut='a_construire' ORDER BY route")}
        portes_silo = dict(db.execute("SELECT silo, max(porte) FROM ref_page WHERE porte IS NOT NULL AND porte != '' GROUP BY silo").fetchall())
        liens = [dict(r) for r in db.execute("SELECT depart, arrivee, ancre, emplacement, portee FROM ref_lien WHERE source='architecture' ORDER BY portee, depart, arrivee")]
        gabarits = [dict(r) for r in db.execute('SELECT nom, pages, blocs FROM ref_gabarit ORDER BY nom')]
        regles = [dict(r) for r in db.execute('SELECT section, texte FROM ref_regle ORDER BY id')]
        # Textes validés dans l'onglet « Contenus » (décision « contenu ») : chapô, textes par bloc, questions et réponses.
        try:
            contenus = {r['cle']: json.loads(r['valeur']) for r in db.execute("SELECT cle, valeur FROM decision WHERE genre='contenu'")}
        except Exception:  # base sans table des décisions (jeux d'essai anciens)
            contenus = {}
        produits = [dict(r) for r in db.execute('SELECT id, nom, prix_ttc, quantite, convives, format, composition, photo FROM ref_produit ORDER BY rowid')] \
            if db.execute("SELECT 1 FROM sqlite_master WHERE name='ref_produit'").fetchone() else []
    pages = []
    for route, p in lignes.items():
        porte = _herite(lignes, route, 'porte') or portes_silo.get(p['silo']) or 'Support'
        phase = _herite(lignes, route, 'phase') or 'Phase 1'
        # Publication : une page optionnelle attend sa validation ; une décision « plus_tard » la garde hors du lancement.
        # Une décision « publication » (back-office du site) prime, même sur une page optionnelle.
        publication = p.get('publication') or ('apres_validation' if p['optionnelle'] else 'lancement')
        pages.append({**{c: p.get(c) for c in CHAMPS}, 'niveau': p['niveau'] or ('Accueil' if route == '/' else 'Page'),
                      'porte': porte, 'phase': phase, 'optionnelle': bool(p['optionnelle']), 'publication': publication, 'au_lancement': publication == 'lancement',
                      **({'contenu': contenus[route]} if route in contenus else {})})
    connues = set(lignes) | {'*'}
    liens = [l for l in liens if l['depart'] in connues and l['arrivee'] in lignes]
    # Adresses du site en ligne absentes du plan ; une destination hors des pages à construire mènerait à une 404.
    redirections = [{'ancienne': r['route_actuelle'], 'nouvelle': r['destination'], 'decide_le': r['decide_le'],
                     'destination_construite': r['destination'] in lignes if r['destination'] else None} for r in outils_seo.redirections_a_prevoir(chemin)]
    return {'genere_le': datetime.now(timezone.utc).isoformat(timespec='seconds'), 'source': "Cerveau SEO de l'Atelier (architecture du 3 novembre 2026 et décisions de l'utilisateur)",
            'pages': pages, 'liens': liens, 'redirections': sorted(redirections, key=lambda r: r['ancienne']),
            'gabarits': gabarits, 'regles': regles, 'produits': produits}


def resume(plan):
    """Le décompte que le cahier des charges cite : pages par porte et phase, liens, redirections."""
    compte = {}
    for p in plan['pages']:
        compte.setdefault(p['porte'], {}).setdefault(p['phase'], 0);compte[p['porte']][p['phase']] += 1
    return {'pages': len(plan['pages']), 'par_porte': compte, 'liens': len(plan['liens']),
            'redirections_decidees': sum(1 for r in plan['redirections'] if r['nouvelle']),
            'redirections_a_decider': [r['ancienne'] for r in plan['redirections'] if not r['nouvelle']],
            'redirections_sans_page': [f"{r['ancienne']} → {r['nouvelle']}" for r in plan['redirections'] if r['destination_construite'] is False],
            'au_lancement': sum(1 for p in plan['pages'] if p['au_lancement']),
            'sans_h1': sum(1 for p in plan['pages'] if not p['h1']), 'sans_title': sum(1 for p in plan['pages'] if p['au_lancement'] and not p['title']),
            'sans_description': sum(1 for p in plan['pages'] if p['au_lancement'] and not p['description'])}


def ecrire(sortie=None, chemin=None):
    """Écrit le plan dans le dépôt du site (remplacement atomique) et rend son décompte. Rien n'est poussé ni publié."""
    sortie = Path(sortie or SORTIE).expanduser();plan = export(chemin)
    sortie.parent.mkdir(parents=True, exist_ok=True)
    provisoire = sortie.with_suffix('.json.tmp')
    provisoire.write_text(json.dumps(plan, ensure_ascii=False, indent=1) + '\n');os.replace(provisoire, sortie)
    return {'fichier': str(sortie), **resume(plan)}
