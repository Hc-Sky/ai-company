"""La bascule : remplacer l'ancien site (www.labelle-table.com) par le nouveau. Remplace la page « Ancien site » (23 novembre 2026).

Trois temps, chaque point calculé quand c'est possible :
1. Avant : ce qui doit être vrai (redirections, vérification du site, staging à jour, textes, pages juridiques, devis vers
   n8n, GA4, photos des plateaux, pages à corriger).
2. Le jour J : les gestes, dans l'ordre (README du site, « Procédure de mise en ligne ») ; jamais faits sans l'utilisateur.
3. Après : les anciennes adresses mènent bien aux nouvelles pages (301), Google voit les nouvelles pages.

Les vérifications réseau (devis en ligne, site en ligne) se font en arrière-plan : la page ne les attend jamais.
"""
import json
import threading
import time
import urllib.error
import urllib.request

from coordination import cerveau, plan_site, site_pilotage

DOMAINE = 'https://www.labelle-table.com'
_RESEAU = {}  # clé → {'le', 'valeur', 'en_cours'}
CACHE = 600


def _lire(url, methode='GET'):
    """(statut, en-têtes, corps) sans suivre les redirections ; None si injoignable."""
    class SansSuite(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None
    try:
        r = urllib.request.build_opener(SansSuite).open(urllib.request.Request(url, method=methode, headers={'User-Agent': 'atelier-bascule'}), timeout=8)
        return r.status, dict(r.headers), r.read(4096)
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), b''
    except (OSError, ValueError):
        return None


def _reseau(cle, fonction, attendre=False):
    """Dernière valeur connue tout de suite ; relue en arrière-plan toutes les 10 minutes (attendre=True : maintenant)."""
    e = _RESEAU.setdefault(cle, {'le': 0.0, 'valeur': None, 'en_cours': False})
    if attendre or (time.time() - e['le'] > CACHE and not e['en_cours']):
        def relire():
            try:
                e['valeur'] = fonction()
            finally:
                e['le'] = time.time();e['en_cours'] = False
        e['en_cours'] = True
        if attendre:
            relire()
        else:
            threading.Thread(target=relire, daemon=True).start()
    return e['valeur']


def devis_pret():
    """La fonction /api/devis du staging dit si n8n est branché (GET : {"pret": bool})."""
    r = _lire(site_pilotage.STAGING + '/api/devis')
    if not r or r[0] != 200:
        return None
    try:
        return bool(json.loads(r[2]).get('pret'))
    except ValueError:
        return None


def nouveau_site_en_ligne():
    """Le domaine sert-il déjà le nouveau site ? (version.json n'existe que sur lui)"""
    r = _lire(DOMAINE + '/version.json')
    return bool(r and r[0] == 200 and b'commit' in r[2])


def redirections_en_ligne(redirections):
    """Chaque ancienne adresse répond 301 vers sa nouvelle page, sur le vrai domaine."""
    resultat = []
    for x in redirections:
        r = _lire(DOMAINE + x['ancienne'])
        cible = (r[1].get('Location') or r[1].get('location') or '') if r else ''
        resultat.append({**x, 'ok': bool(r and r[0] == 301 and cible.rstrip('/').endswith(x['nouvelle'].rstrip('/')))})
    return resultat


def _point(cle, titre, etat, detail, lien=None, qui='Atelier'):
    return {'cle': cle, 'titre': titre, 'etat': etat, 'detail': detail, 'lien': lien, 'qui': qui}


def etat(chemin=None, attendre=False):
    plan = plan_site.export(chemin)
    publiees = {p['route']: p for p in plan['pages'] if p['au_lancement']}
    redirections = [x for x in plan['redirections'] if x['nouvelle']]
    a_decider = [x for x in plan['redirections'] if not x['nouvelle']]
    mortes = [x for x in redirections if x['nouvelle'] not in publiees]
    pages = site_pilotage.pages(chemin)
    en_ligne = [p for p in pages if p['etat'] == 'en_ligne']
    sans_texte = [p for p in en_ligne if not p['textes_complets'] and p['gabarit'] != 'LegalPage']
    juridiques = [p for p in en_ligne if p['gabarit'] == 'LegalPage' and not p['textes_complets']]
    a_corriger = [p for p in en_ligne if any(x['type'] in ('seo', 'coherence') for x in p['problemes'])]
    produits = site_pilotage.produits(chemin)
    sans_photo = [x['nom'] for x in produits if x.get('en_ligne') and not x.get('photo')]
    controle = site_pilotage.derniere_mise_en_ligne() or {}
    pub = site_pilotage.publication(chemin, attendre=attendre) if chemin is None else {'nombre': 0, 'ci': None}
    devis = _reseau('devis', devis_pret, attendre) if chemin is None else None
    try:
        from coordination import google_seo
        ga4 = bool((google_seo.configuration() or {}).get('ga4_propriete'))
    except Exception:
        ga4 = False

    avant = [
        _point('redirections', 'Anciennes adresses redirigées', 'ok' if redirections and not a_decider and not mortes else 'a_faire',
               f"{len(redirections)} ancienne(s) adresse(s) mènent à une page publiée" + (f" ; {len(a_decider)} à décider" if a_decider else '')
               + (f" ; {len(mortes)} mènent à une page non publiée" if mortes else ''), '#redirections'),
        _point('verification', 'Site vérifié sans erreur', 'ok' if controle.get('ok') else 'a_faire',
               'Liens, titres, pages, sitemap et anciennes adresses : aucune erreur à la dernière vérification.' if controle.get('ok')
               else 'Lancer « Envoyer sur le staging » : la vérification se fait d’abord.', '/site'),
        _point('staging', 'Staging à jour', 'ok' if not pub['nombre'] and (pub.get('ci') or {}).get('etat') != 'echec' else 'a_faire',
               'Le site de test montre la dernière version.' if not pub['nombre'] else f"{pub['nombre']} changement(s) pas encore envoyé(s).", site_pilotage.STAGING),
        _point('textes', 'Textes des pages écrits', 'ok' if not sans_texte else 'a_faire',
               'Toutes les pages publiées ont leurs textes.' if not sans_texte else f"{len(sans_texte)} page(s) avec des blocs vides : " + ', '.join(p['titre'] for p in sans_texte[:4]) + ('…' if len(sans_texte) > 4 else '') + ' (Nina dans l’éditeur).',
               f"/site/page?route={sans_texte[0]['route']}" if sans_texte else None, 'Vous'),
        _point('juridique', 'Mentions légales, CGV, confidentialité', 'ok' if not juridiques else 'attente',
               'Textes juridiques en place.' if not juridiques else 'En attente des informations de la société (raison sociale, SIRET, siège, directeur de publication).',
               f"/site/page?route={juridiques[0]['route']}" if juridiques else None, 'Vous'),
        _point('devis', 'Formulaire de devis branché sur n8n', 'ok' if devis else ('attente' if devis is False else 'inconnu'),
               'Les demandes partent vers n8n (ERP et e-mail à Logan).' if devis else
               'En attente du workflow n8n du collègue : trois réglages à poser dans Cloudflare (N8N_WEBHOOK_URL, N8N_BASIC_USER, N8N_BASIC_PASSWORD).' if devis is False
               else 'Vérification en cours…', None, 'Collègue'),
        _point('ga4', 'Mesure d’audience (GA4)', 'ok' if ga4 else 'a_faire',
               'GA4 relié à l’Atelier.' if ga4 else 'Créer la propriété GA4 et la balise dans Tag Manager (README du site, « Mesure d’audience »).', '/statistiques', 'Vous'),
        _point('photos', 'Photos des plateaux', 'ok' if not sans_photo else 'a_faire',
               'Chaque plateau en vente a sa photo.' if not sans_photo else 'Sans photo : ' + ', '.join(sans_photo) + '.', '/site?onglet=plateaux', 'Vous'),
        _point('corriger', 'Pages sans problème SEO', 'ok' if not a_corriger else 'a_faire',
               'Aucun problème de titre, de description ou de cohérence.' if not a_corriger else f"{len(a_corriger)} page(s) à corriger.", '/site?onglet=a_corriger', 'Vous'),
    ]
    jour_j = [
        'Dans GitHub (dépôt du site) › Settings › Environments › production : poser PUBLIC_INDEXABLE=true, PUBLIC_GTM_ID et SITE_URL=https://www.labelle-table.com.',
        'Relancer l’envoi : le site est recompilé indexable, avec la mesure d’audience.',
        'Dans Cloudflare : rattacher www.labelle-table.com au projet lbt-staging (il quitte l’ancien projet la-belle-table, gardé tel quel en secours).',
        'Règle de redirection de la zone : labelle-table.com → https://www.labelle-table.com (301, chemin et paramètres gardés).',
        'Poser les réglages n8n du formulaire de devis sur le projet, s’ils ne le sont pas déjà.',
        'Vérifier : anciennes adresses en 301, robots.txt ouvert, plus de noindex (section « Après » ci-dessous).',
        'Soumettre https://www.labelle-table.com/sitemap-index.xml dans Search Console.',
    ]
    bascule_faite = _reseau('bascule', nouveau_site_en_ligne, attendre) if chemin is None else False
    en_ligne_redirections = _reseau('redirections', lambda: redirections_en_ligne(redirections), attendre) if bascule_faite else None
    restants = [p for p in avant if p['etat'] != 'ok']
    return {'avant': avant, 'restants': len(restants), 'pret': not restants, 'jour_j': jour_j, 'bascule_faite': bascule_faite,
            'redirections': en_ligne_redirections or [{**x, 'ok': None} for x in redirections], 'a_decider': a_decider, 'domaine': DOMAINE}
