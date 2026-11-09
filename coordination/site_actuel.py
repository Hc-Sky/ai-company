"""Phase 5, partie 1 : état du site actuel de La Belle Table, avant migration. Calculé sans modèle.

Sources : audit Semrush du 27 octobre 2026 (couche brute du cerveau) et Search Console (`google_seo`, lecture seule).
Chaque constat cite ses chiffres ; aucun n'est une autorisation d'agir. Les redirections restent décidées par l'utilisateur.
"""
from collections import Counter
from urllib.parse import urlparse

from coordination import cerveau, google_seo, outils_seo

MARQUE = ('belle', 'labelle', 'la-belle')
# Problèmes Semrush traduits ; un libellé inconnu reste affiché tel quel.
PROBLEMES = {
    'Duplicate title tag': 'title en double', 'Duplicate content': 'contenu en double', 'Broken internal links': 'liens internes cassés',
    'Duplicate meta descriptions': 'meta description en double', 'Low word count': 'peu de texte', 'Low text to HTML ratio': 'peu de texte par rapport au code',
    'Unminified JavaScript and CSS files': 'JavaScript et CSS non minifiés', 'No HSTS support': 'HSTS absent (sécurité HTTPS)',
    'Permanent redirects': 'redirections permanentes', 'Pages with only one internal link': 'une seule page y mène', '4xx errors': 'erreur 4xx (page introuvable)',
}


def marque(requete):
    return any(m in requete.lower().replace(' ', '') or m in requete.lower() for m in MARQUE)


def _probleme(libelle):
    nom = libelle.rsplit(' (', 1)[0]
    return PROBLEMES.get(nom, nom)


def pages_auditees(chemin=None):
    """Les URL de l'audit regroupées par chemin : l'hôte (avec ou sans www) et l'extension .html sont des variantes."""
    groupes = {}
    for p in outils_seo.audit_site(chemin):
        cle = p['route'].replace('.html', '').rstrip('/') + '/'
        g = groupes.setdefault(cle, {'route': cle, 'titre': '', 'variantes': {}, 'problemes': set(), 'dans_le_plan': p['dans_le_plan']})
        g['variantes'][p['url']] = str(p['statut_http'])
        g['titre'] = g['titre'] or p['titre']
        g['problemes'] |= {_probleme(x) for x in p['problemes']}
    for g in groupes.values():
        g['problemes'] = sorted(g['problemes'])
        g['technique'] = g['route'].rstrip('/').endswith(('.txt', '.xml')) or g['route'].startswith('/cdn-cgi/')
    return sorted(groupes.values(), key=lambda g: (g['technique'], g['route']))


def search_console(chemin=None):
    """Totaux, pages et requêtes sur toute la période disponible, plus le sitemap et les détecteurs."""
    etat = google_seo.etat(chemin)
    if not etat['lignes']:
        return {'etat': etat}
    with google_seo._db(chemin) as db:
        totaux = db.execute('SELECT count(*) AS jours, min(date) AS du, max(date) AS au, sum(clics) AS clics, sum(impressions) AS impressions, '
                            'sum(position*impressions)/max(sum(impressions),1) AS position FROM gsc_total').fetchone()
        pages = [dict(r) for r in db.execute('SELECT page, route, sum(clics) AS clics, sum(impressions) AS impressions, '
                                             'sum(position*impressions)/max(sum(impressions),1) AS position FROM gsc_ligne GROUP BY page ORDER BY impressions DESC')]
        requetes = [dict(r) for r in db.execute('SELECT requete, sum(clics) AS clics, sum(impressions) AS impressions, '
                                                'sum(position*impressions)/max(sum(impressions),1) AS position, group_concat(DISTINCT route) AS routes '
                                                'FROM gsc_ligne GROUP BY requete ORDER BY impressions DESC')]
        sitemaps = [dict(r) for r in db.execute('SELECT * FROM gsc_sitemap ORDER BY chemin')]
    for ligne in pages + requetes:
        ligne['position'] = round(ligne['position'], 1)
    for r in requetes:
        r['marque'] = marque(r['requete'])
    sans_marque = [r for r in requetes if not r['marque']]
    return {'etat': etat, 'totaux': {**dict(totaux), 'position': round(totaux['position'] or 0, 1)}, 'pages': pages,
            'marque': [r for r in requetes if r['marque']], 'sans_marque': sans_marque[:25], 'sans_marque_total': len(sans_marque),
            'impressions_marque': sum(r['impressions'] for r in requetes if r['marque']), 'impressions_lignes': sum(r['impressions'] for r in requetes),
            'sitemaps': sitemaps, 'detecteurs': google_seo.detecteurs(chemin=chemin)}


def constats(pages, gsc, redirections):
    """Les points à retenir, du plus important au moins important ; chacun avec ses chiffres."""
    sortie = []
    doubles = [p['route'] for p in pages if not p['technique'] and len({urlparse(u).netloc for u, s in p['variantes'].items() if s == '200'}) >= 2]
    if doubles:
        sortie.append(('haute', 'Le site répond avec et sans « www »',
                       f"{len(doubles)} page(s) s'affichent à la fois sur labelle-table.com et www.labelle-table.com ({', '.join(doubles)}). "
                       "Google voit deux copies de chaque page. Le nouveau site devra rediriger l'une des deux adresses vers l'autre."))
    for s in gsc.get('sitemaps', []):
        if s.get('erreurs') or not s.get('indexes'):
            sortie.append(('haute', 'Sitemap en erreur', f"{s['chemin']} : {s.get('erreurs') or 0} erreur(s), {s.get('indexes') or 0} page indexée selon Google. "
                                                       "Le détail est dans Search Console › Sitemaps. Le nouveau site devra fournir un sitemap valide."))
    sans_destination = [r for r in redirections if not r['destination']]
    if sans_destination:
        sortie.append(('haute', 'Redirections à décider', f"{len(sans_destination)} adresse(s) actuelle(s) n'ont pas encore de destination dans le nouveau site : "
                                                          + ', '.join(r['route_actuelle'] for r in sans_destination) + '. Sans redirection, elles finiront en erreur 404.'))
    if gsc.get('marque'):
        principale = gsc['marque'][0]
        if principale['position'] > 3:
            sortie.append(('moyenne', 'Mal placé sur son propre nom', f"« {principale['requete']} » : position moyenne {principale['position']} "
                                                                       f"({principale['impressions']} impressions, {principale['clics']} clics)."))
    if gsc.get('totaux'):
        t = gsc['totaux'];part = round(100 * gsc['impressions_marque'] / gsc['impressions_lignes']) if gsc['impressions_lignes'] else 0
        loin = [r for r in gsc['sans_marque'] if r['position'] > 20]
        sortie.append(('moyenne', 'Visibilité presque uniquement sur la marque',
                       f"Du {t['du']} au {t['au']} ({t['jours']} jours) : {t['clics']} clics, {t['impressions']} impressions. "
                       f"{part} % des impressions détaillées viennent de recherches sur le nom ; {len(loin)} requête(s) métier sur {gsc['sans_marque_total']} sont au-delà de la 20e place."))
    cannibal = (gsc.get('detecteurs') or {}).get('cannibalisation') or []
    for c in cannibal[:2]:
        sortie.append(('moyenne', 'Deux pages se disputent une recherche', f"« {c['requete']} » : " + ', '.join(f"{p['route']} ({p['part']} %, position {p['position']})" for p in c['pages']) + '.'))
    compte = Counter(x for p in pages if not p['technique'] for x in p['problemes'])
    if compte:
        sortie.append(('basse', 'Problèmes techniques relevés par Semrush', ', '.join(f'{nom} ({n} pages)' for nom, n in compte.most_common(8)) + '.'))
    return [{'niveau': n, 'titre': t, 'detail': d} for n, t, d in sortie]


def rapport(chemin=None):
    pages = pages_auditees(chemin)
    gsc = search_console(chemin)
    redirections = outils_seo.redirections_a_prevoir(chemin)
    with cerveau.connecter(chemin or cerveau.BASE) as db:
        plan = db.execute("SELECT count(*) FROM ref_page WHERE statut='a_construire'").fetchone()[0]
    return {'pages': pages, 'contenu': [p for p in pages if not p['technique']], 'search_console': gsc, 'redirections': redirections,
            'plan_a_construire': plan, 'constats': constats(pages, gsc, redirections)}
