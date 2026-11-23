"""Textes des pages du nouveau site, rédigés par Nina depuis le cerveau, contrôlés sans modèle, validés par l'utilisateur.

Décisions de l'utilisateur du 10 novembre 2026 :
- tout part du cerveau : mot-clé, variantes placées, parent, sous-pages, pages sœurs, Search Console, promesses validées ;
- questions et réponses : uniquement des faits validés (consignes et promesses), jamais de prix, minimum, allergène ou délai inventé ;
- validation mixte : les pages principales une par une ; les autres en groupe quand les contrôles ne signalent rien,
  sauf un échantillon tiré au hasard dans chaque lot, à relire ;
- textes nécessitant des informations réelles (mentions légales, CGV, histoire de la maison) : pas rédigés ici.

Chaque gabarit déclare les blocs à écrire (BLOCS), alignés sur src/data/gabarits.ts du site. Une page validée devient la
décision « contenu » du cerveau ; plan_site l'exporte, le site affiche les textes à la place des mentions « à rédiger ».
"""
from datetime import datetime, timezone
import json
import random
import re
import threading
import uuid

from coordination import cerveau, nina, outils_seo as o, plan_site, redaction_seo, referentiel
from coordination.referentiel import cle

PRINCIPAUX = ('Accueil', 'Pilier', 'Catégorie')
# Blocs à rédiger par gabarit : titre du bloc texte (celui du site) → longueur visée en mots ; chapô ; nombre de questions.
BLOCS = {
    'HomePage': {'chapo': False, 'textes': {'La Belle Table': (150, 250)}, 'faq': (3, 5)},
    'PillarPage': {'chapo': True, 'textes': {'Bien choisir': (500, 800)}, 'faq': (4, 6)},
    'CategoryPage': {'chapo': True, 'textes': {'À savoir': (300, 450)}, 'faq': (3, 5)},
    'CityPage': {'chapo': True, 'textes': {'Où nous livrons': (120, 220), 'Votre traiteur sur place': (200, 320)}, 'faq': (3, 5)},
    'ContentPage': {'chapo': True, 'textes': {'En détail': (300, 450)}, 'faq': (3, 4)},
    'LightPage': {'chapo': True, 'textes': {'En bref': (120, 180)}, 'faq': None},
    'GuidePage': {'chapo': True, 'textes': {'L’article': (900, 1300)}, 'faq': (4, 6)},
    'FaqPage': {'chapo': True, 'textes': {}, 'faq': (8, 12)},
    'GalleryPage': {'chapo': True, 'textes': {}, 'faq': None},
    'QuoteFormPage': {'chapo': True, 'textes': {}, 'faq': None},
    'StaticPage': {'chapo': True, 'textes': {}, 'faq': None},  # « Notre maison » : informations réelles fournies par La Belle Table
}
CHAPO = (35, 60)
REPONSE = (25, 90)
MAX_PROPOSITIONS = 3
# Lot 3 (16 novembre 2026) : une page publiée dont le texte ignore des variantes absorbées (pages fusionnées) est reprise
# par Nina à partir du texte en ligne ; la nouvelle version passe par la même validation.
ENRICHIR = 'a_enrichir'
VARIANTE_FUSIONNEE = 'variante (page fusionnée)'
VERROU = threading.Lock()
TABLES = '''
CREATE TABLE IF NOT EXISTS contenu_page(route TEXT PRIMARY KEY, lot TEXT NOT NULL, statut TEXT NOT NULL, contenu TEXT NOT NULL, pourquoi TEXT,
  echantillon INTEGER NOT NULL DEFAULT 0, propose_le TEXT NOT NULL, remarque TEXT, validee TEXT, decide_le TEXT, precedentes TEXT NOT NULL DEFAULT '[]');
CREATE TABLE IF NOT EXISTS contenu_variante_traitee(route TEXT NOT NULL, cle TEXT NOT NULL, le TEXT NOT NULL, PRIMARY KEY(route, cle));
CREATE TABLE IF NOT EXISTS contenu_lot(id TEXT PRIMARY KEY, routes TEXT NOT NULL, statut TEXT NOT NULL, debut TEXT NOT NULL, fin TEXT, usage TEXT, erreur TEXT);
'''
FORMAT = {'type': 'object', 'additionalProperties': False, 'required': ['pages'], 'properties': {'pages': {'type': 'array', 'items': {
    'type': 'object', 'additionalProperties': False, 'required': ['route', 'chapo', 'textes', 'faq', 'pourquoi'],
    'properties': {
        'route': {'type': 'string'}, 'chapo': {'type': 'string'}, 'pourquoi': {'type': 'string'},
        'textes': {'type': 'array', 'items': {'type': 'object', 'additionalProperties': False, 'required': ['titre', 'texte'],
                                              'properties': {'titre': {'type': 'string'}, 'texte': {'type': 'string'}}}},
        'faq': {'type': 'array', 'items': {'type': 'object', 'additionalProperties': False, 'required': ['question', 'reponse'],
                                           'properties': {'question': {'type': 'string'}, 'reponse': {'type': 'string'}}}}}}}}}
# Promesses que la consigne interdit tant que les données ne les portent pas : signalées, jamais corrigées en silence.
A_VERIFIER = re.compile(r'€|\beuros?\b|\bgratuit|\bofferte?s?\b|\bbio\b|(?:produits?|ingrédients?|producteurs?|fournisseurs?)\s+(?:locaux|locale?s?|régionaux)|circuits? courts?|fait[s]? maison|artisan|minimum|allerg|avis client|étoiles|depuis \d|\bans d', re.I)
# Textes trop courts pour une comparaison juste (quelques phrases de promesses validées reviennent partout).
MIN_COMPARAISON = 120
LIEN = re.compile(r'\[([^\]]+)\]\(([^)\s]+)\)')


def connecter(chemin=None):
    db = cerveau.connecter(chemin or cerveau.BASE);db.executescript(TABLES)
    return db


def maintenant():
    return datetime.now(timezone.utc).isoformat()


def mots(texte):
    return len(re.findall(r"[\wÀ-ÿ’'-]+", LIEN.sub(r'\1', texte or '')))


def pages_a_ecrire(chemin=None):
    """Pages au lancement dont le gabarit a des blocs à écrire, avec leur rang de priorité (comme la rédaction des balises)."""
    return [p for p in redaction_seo.pages_au_lancement(chemin) if p['gabarit'] in BLOCS]


def prochaines(taille=None, chemin=None, pages=None):
    """Le prochain lot : refusées d'abord, puis pages principales (2 par appel, textes longs), puis les autres (4 par appel)."""
    with connecter(chemin) as db:
        suivies = {r['route']: dict(r) for r in db.execute('SELECT route, statut, precedentes FROM contenu_page')}
    a_reprendre, a_enrichir, nouvelles = [], [], []
    for p in sorted(pages if pages is not None else pages_a_ecrire(chemin), key=redaction_seo.priorite):
        s = suivies.get(p['route'])
        if s is None:
            nouvelles.append(p)
        elif s['statut'] == 'a_reprendre' and len(json.loads(s['precedentes'])) + 1 < MAX_PROPOSITIONS:
            a_reprendre.append(p)
        elif s['statut'] == ENRICHIR:
            a_enrichir.append(p)
    file = a_reprendre + a_enrichir + nouvelles
    if not file:
        return []
    principale = file[0]['niveau'] in PRINCIPAUX or file[0]['gabarit'] in ('GuidePage', 'CityPage', 'HomePage', 'FaqPage')
    taille = taille or (2 if principale else 4)
    return [p for p in file if (p['niveau'] in PRINCIPAUX or p['gabarit'] in ('GuidePage', 'CityPage', 'HomePage', 'FaqPage')) == principale][:taille]


def contexte(chemin=None):
    """Plan et pages calculés une fois (l'export du plan relit tout le cerveau) ; passé aux fonctions qui en ont besoin."""
    plan = plan_site.export(chemin)
    volumes = {p['route']: p for p in redaction_seo.pages_au_lancement(chemin)}
    return {'plan': plan, 'pages': {r: p for r, p in volumes.items() if p['gabarit'] in BLOCS}}


def autorises(route, chemin=None, ctx=None):
    """Les pages vers lesquelles le texte peut faire un lien : celles du maillage de la page, plus le devis et la FAQ."""
    plan = (ctx or contexte(chemin))['plan']
    publiees = {p['route']: p for p in plan['pages'] if p['au_lancement']}
    cibles = {l['arrivee'] for l in plan['liens'] if l['depart'] == route}
    page = publiees.get(route, {})
    if page.get('parent'):
        cibles.add(page['parent'])
    cibles |= {r for r, p in publiees.items() if p.get('parent') == route}
    cibles |= {r for r in ('/devis/', '/faq/') if r in publiees}
    return {r: publiees[r]['titre'] for r in sorted(cibles) if r in publiees and r != route and 'Legal' not in (publiees[r]['gabarit'] or '')}


def brief(route, chemin=None, ctx=None):
    """Le brief d'une page, sans modèle : fiche du cerveau, balises décidées, blocs et longueurs, liens permis."""
    ctx = ctx or contexte(chemin)
    f = redaction_seo.fiche(route, chemin)
    page = ctx['pages'][route]
    b = BLOCS[page['gabarit']]
    with connecter(chemin) as db:
        soeurs = [r['titre'] for r in db.execute("SELECT titre FROM ref_page WHERE parent=? AND route != ? AND statut='a_construire' ORDER BY volume DESC LIMIT 8", (page['parent'], route))] if page['parent'] else []
    return {**f, 'gabarit': page['gabarit'], 'porte': page['porte'], 'phase': page['phase'], 'h1': page['h1'] or f['h1'], 'title': page['title'], 'description': page['description'],
            'pages_soeurs': soeurs, 'liens_permis': autorises(route, chemin, ctx),
            'a_ecrire': {'chapo': f'{CHAPO[0]} à {CHAPO[1]} mots' if b['chapo'] else 'non',
                         'textes': {t: f'{a} à {z} mots' for t, (a, z) in b['textes'].items()},
                         'faq': f"{b['faq'][0]} à {b['faq'][1]} questions" if b['faq'] else 'non'}}


def consigne(briefs, chemin=None):
    profil = nina.PROFIL.read_text() if nina.PROFIL.is_file() else ''
    decisions = '\n'.join('- ' + t for t in o.consignes_utilisateur(chemin)) or '- aucune'
    with connecter(chemin) as db:
        gabarits = {r['nom']: r['blocs'] for r in db.execute('SELECT nom, blocs FROM ref_gabarit')}
    blocs = '\n'.join(f'- {g} : {gabarits[g]}' for g in sorted({b['gabarit'] for b in briefs if b['gabarit'] in gabarits}))
    return f'''Tu es Nina, experte SEO et rédactrice de La Belle Table (traiteur haut de gamme, plateaux composés pièce par pièce, de Monaco à Saint-Tropez). Tu écris les textes de {len(briefs)} pages du nouveau site.

{profil}

## Ce que tu écris, page par page (champ « a_ecrire » de chaque brief)
- « chapo » : l'introduction sous le H1, qui reprend le mot-clé principal dans sa forme correcte et dit ce que la page propose. Chaîne vide si « non ».
- « textes » : un élément par titre listé, avec ce titre exact. Markdown simple seulement : paragraphes, intertitres « ## », listes « - », gras « ** ».
- « faq » : questions que se pose réellement un client, réponses de {REPONSE[0]} à {REPONSE[1]} mots. Tableau vide si « non ».
- « pourquoi » : une phrase en français : mot-clé et variantes placés, choix de structure.

## Règles SEO
- Le mot-clé principal apparaît naturellement dans le chapô et dans le premier paragraphe du texte, dans sa forme correcte (accents) ; les variantes placées (« variantes_placees ») sont reprises là où elles se lisent bien, une ou deux fois, jamais en accumulation. Une variante notée « H2 » devient un intertitre « ## ».
- Respecte les longueurs demandées. Pas de remplissage : chaque paragraphe apporte une information utile à quelqu'un qui commande.
- Liens internes : 2 à 4 par texte long, sous la forme [ancre](/route/), uniquement vers « liens_permis », avec pour ancre le titre de la page cible ou une formulation naturelle qui le contient.
- Chaque page est unique : ne recopie pas les phrases d'une autre page du lot ; varie les angles (usage, moment, format, nombre de convives, présentation).
- Pages dont la langue est « en » : tout en anglais.

## Pages à enrichir (champ « enrichir » d'un brief)
- Repars du « texte_en_ligne » : garde sa structure, ses intertitres, ses faits, ses liens et ce qui se lit bien. Ce n'est pas une réécriture.
- Intègre naturellement chaque recherche de « variantes_a_integrer » (pages fusionnées dans celle-ci) : dans une phrase utile, une question de la FAQ, ou un intertitre « ## » pour les plus recherchées. Une ou deux fois chacune, jamais en liste de mots-clés.
- Ajoute au besoin un paragraphe ou une partie qui répond vraiment à ces recherches, dans les longueurs demandées. Le « pourquoi » dit où chaque variante est placée.

## Règles de vérité (elles priment)
- Uniquement les faits des briefs et les promesses autorisées ci-dessous. Aucun prix, minimum de commande, nombre de pièces, allergène, ingrédient précis, délai ou zone non listés ; aucun avis client, aucune ancienneté, aucune mention « bio », « local » ou « fait maison ».
- Questions et réponses : uniquement des faits validés (commande en ligne ou par devis, 24 h/24, livraison le lendemain pour une commande avant minuit, zone de Monaco à Saint-Tropez, livraison à l'adresse choisie, plateaux livrés fermés et prêts à poser…). Si la vraie réponse dépend d'une donnée absente (prix, quantités), oriente vers le devis sans inventer.
- Tu peux décrire l'usage d'un plateau (pour un apéritif, une réception, un bureau) et l'expérience de recevoir, sans affirmer de composition précise.

## Décisions de l'utilisateur (elles font foi)
{decisions}

## Gabarits des pages du lot
{blocs or '- aucun'}

## Briefs (cerveau SEO)
{json.dumps(briefs, ensure_ascii=False, indent=1, default=str)}
'''


def texte_complet(c):
    return '\n'.join([c.get('chapo') or ''] + [t['texte'] for t in c.get('textes', [])] + [q['question'] + ' ' + q['reponse'] for q in c.get('faq', [])])


def bardeaux(texte, n=5):
    m = [cle(x) for x in re.findall(r"[\wÀ-ÿ’'-]+", texte or '')]
    return {' '.join(m[i:i + n]) for i in range(max(0, len(m) - n + 1))}


def controles(b, c, autres, reference):
    """Contrôles indicatifs, sans modèle. `autres` : {route: bardeaux} des autres pages ; `reference` : texte des données."""
    alertes = []
    attendu = BLOCS[b['gabarit']]
    mot = (b.get('mot_cle_principal') or {}).get('texte')
    tout = texte_complet(c)
    if attendu['chapo']:
        n = mots(c.get('chapo'))
        if not CHAPO[0] * .75 <= n <= CHAPO[1] * 1.25:
            alertes.append(f'chapô : {n} mots (visé : {CHAPO[0]} à {CHAPO[1]})')
    rendus = {t['titre']: t['texte'] for t in c.get('textes', [])}
    for titre, (a, z) in attendu['textes'].items():
        n = mots(rendus.get(titre))
        if not n:
            alertes.append(f'« {titre} » : absent')
        elif not a * .75 <= n <= z * 1.25:
            alertes.append(f'« {titre} » : {n} mots (visé : {a} à {z})')
    if attendu['faq']:
        nq = len(c.get('faq', []))
        if not attendu['faq'][0] <= nq <= attendu['faq'][1]:
            alertes.append(f'questions : {nq} (visé : {attendu["faq"][0]} à {attendu["faq"][1]})')
    if mot and b.get('langue') == 'fr' and not present(mot, tout):
        alertes.append(f'mot-clé « {mot} » absent des textes')
    permis = set(b['liens_permis'])
    for _, href in LIEN.findall(tout):
        if href not in permis:
            alertes.append(f'lien non permis : {href}')
    douteux = nina.chiffres_non_retrouves(tout, reference)
    if douteux:
        alertes.append('chiffre absent des données : ' + ', '.join(douteux[:6]))
    promesses = sorted({m.group(0).lower() for m in A_VERIFIER.finditer(tout)})
    if promesses:
        alertes.append('promesse à vérifier : ' + ', '.join(promesses))
    if b.get('langue') == 'fr':
        fautes = sorted({m.group(0).strip() for f in redaction_seo.FAUTES for m in f.finditer(LIEN.sub(r'\1', tout))})
        if fautes:
            alertes.append('orthographe à vérifier : ' + ', '.join(fautes[:6]))
    mien = bardeaux(tout)
    if len(mien) >= MIN_COMPARAISON:  # part des séquences de 5 mots de cette page déjà présentes dans une autre page
        for route, leurs in autres.items():
            if len(leurs) >= MIN_COMPARAISON and len(mien & leurs) / len(mien) > .25:
                alertes.append(f'texte trop proche de {route}');break
    return alertes


def _singulier(texte):
    """Pluriels ramenés au singulier (« entreprises », « plateaux » → « entreprise », « plateau ») pour comparer."""
    return ' '.join(m[:-1] if len(m) > 3 and m[-1] in 'sx' else m for m in cle(texte).split())


def present(mot, texte):
    """Le mot-clé dans le texte, en forme normalisée, au singulier, avec au plus deux petits mots intercalés
    (« traiteur à Cannes », « repas pour les entreprises »)."""
    mots_cle = _singulier(mot).split()
    motif = r'(?:\s+\w{1,4}){0,2}\s+'.join(re.escape(m) for m in mots_cle)  # « pour un », « avec des »…
    return bool(re.search(rf'\b{motif}\b', _singulier(texte)))


def nettoyer(brut, b):
    """La proposition rendue, ramenée aux blocs attendus (titres exacts, longueurs bornées)."""
    attendu = BLOCS[b['gabarit']]
    textes = {(t.get('titre') or '').strip(): (t.get('texte') or '').strip() for t in brut.get('textes', [])}
    return {'chapo': ' '.join((brut.get('chapo') or '').split()) if attendu['chapo'] else '',
            'textes': [{'titre': t, 'texte': textes.get(t, '')} for t in attendu['textes']],
            'faq': [{'question': ' '.join((q.get('question') or '').split()), 'reponse': ' '.join((q.get('reponse') or '').split())}
                    for q in brut.get('faq', []) if q.get('question') and q.get('reponse')][:14] if attendu['faq'] else []}


def contenu_en_ligne(route, chemin=None):
    """Le texte publié d'une page (décision « contenu »), dans le format des propositions."""
    from coordination import site_pilotage
    p = site_pilotage.page(route, chemin)
    return {'chapo': p['chapo'] or '', 'textes': [t for t in p['textes'] if t['texte']], 'faq': lire_faq(p['faq'] or '')}


def variantes_absentes(route, chemin=None, contenu=None):
    """Les variantes absorbées par la page (pages fusionnées) que son texte en ligne n'emploie pas encore."""
    texte = texte_complet(contenu or contenu_en_ligne(route, chemin))
    with connecter(chemin) as db:
        traitees = {r['cle'] for r in db.execute('SELECT cle FROM contenu_variante_traitee WHERE route=?', (route,))}
    return [v for v in redaction_seo.fiche(route, chemin)['variantes_placees']
            if v['emplacement'] == VARIANTE_FUSIONNEE and cle(v['texte']) not in traitees and not present(v['texte'], texte)]


def a_enrichir(chemin=None):
    """Les pages publiées et validées à enrichir, par priorité, avec leurs variantes absentes."""
    with connecter(chemin) as db:
        suivies = {r['route']: r['statut'] for r in db.execute('SELECT route, statut FROM contenu_page')}
    liste = []
    for p in sorted(pages_a_ecrire(chemin), key=redaction_seo.priorite):
        if suivies.get(p['route']) in ('propose', 'a_reprendre', ENRICHIR):
            continue  # déjà en cours : la version en attente sera d'abord décidée
        contenu = contenu_en_ligne(p['route'], chemin)
        if not texte_complet(contenu).strip():
            continue  # page pas encore écrite : la rédaction normale s'en charge
        absentes = variantes_absentes(p['route'], chemin, contenu)
        if absentes:
            liste.append({'route': p['route'], 'variantes': absentes})
    return liste


def preparer_enrichissement(routes=None, chemin=None):
    """Met les pages dans la file de Nina (statut « a_enrichir ») ; le texte en ligne sert de base. Rien n'est publié."""
    choisies = [x for x in a_enrichir(chemin) if routes is None or x['route'] in routes]
    with connecter(chemin) as db:
        for x in choisies:
            base = json.dumps(contenu_en_ligne(x['route'], chemin), ensure_ascii=False)
            remarque = 'Enrichir avec : ' + ', '.join(v['texte'] for v in x['variantes'])
            if db.execute('SELECT 1 FROM contenu_page WHERE route=?', (x['route'],)).fetchone():
                db.execute('UPDATE contenu_page SET statut=?, contenu=?, remarque=?, decide_le=? WHERE route=?', (ENRICHIR, base, remarque, maintenant(), x['route']))
            else:
                db.execute('INSERT INTO contenu_page(route, lot, statut, contenu, propose_le, remarque) VALUES(?,?,?,?,?,?)',
                           (x['route'], 'enrichissement', ENRICHIR, base, maintenant(), remarque))
    return [x['route'] for x in choisies]


def rediger(routes, appeler=None, chemin=None):
    appeler = appeler or (lambda texte: nina.appeler_codex(texte, FORMAT))
    with connecter(chemin) as db:
        suivies = {r['route']: dict(r) for r in db.execute('SELECT * FROM contenu_page')}
    briefs, ctx = [], contexte(chemin)
    for r in routes:
        b = brief(r, chemin, ctx)
        s = suivies.get(r)
        if s and s['statut'] == 'a_reprendre':
            b['refus'] = {'proposition': json.loads(s['contenu']), 'remarque': s['remarque']}
        elif s and s['statut'] == ENRICHIR:
            b['enrichir'] = {'texte_en_ligne': json.loads(s['contenu']), 'variantes_a_integrer': [v['texte'] for v in variantes_absentes(r, chemin)]}
        briefs.append(b)
    brut, usage = appeler(consigne(briefs, chemin))
    rendues = {(p.get('route') or '').strip(): p for p in brut.get('pages', [])}
    return {b['route']: ({**nettoyer(rendues[b['route']], b), 'pourquoi': ' '.join((rendues[b['route']].get('pourquoi') or '').split())} if b['route'] in rendues else None) for b in briefs}, usage


def enregistrer(lot, propositions, chemin=None, tirage=None):
    """Proposées ; dans un lot de pages secondaires, une page tirée au hasard est marquée « échantillon » (à relire)."""
    tirage = tirage or random.Random()
    rendues = [r for r, c in propositions.items() if c]
    echantillon = None
    with connecter(chemin) as db:
        niveaux = {p['route']: p for p in pages_a_ecrire(chemin)}
        secondaires = [r for r in rendues if niveaux.get(r, {}).get('niveau') not in PRINCIPAUX]
        if secondaires:
            echantillon = tirage.choice(secondaires)
        for r in rendues:
            c = dict(propositions[r]);pourquoi = c.pop('pourquoi', '')
            avant = db.execute('SELECT * FROM contenu_page WHERE route=?', (r,)).fetchone()
            precedentes = json.loads(avant['precedentes']) if avant else []
            if avant:
                precedentes.append({'contenu': json.loads(avant['contenu']), 'remarque': avant['remarque'], 'propose_le': avant['propose_le']})
            db.execute('INSERT OR REPLACE INTO contenu_page(route, lot, statut, contenu, pourquoi, echantillon, propose_le, precedentes) VALUES(?,?,?,?,?,?,?,?)',
                       (r, lot, 'propose', json.dumps(c, ensure_ascii=False), pourquoi, int(r == echantillon), maintenant(), json.dumps(precedentes, ensure_ascii=False)))


def lancer(taille=None, appeler=None, attendre=False):
    routes = [p['route'] for p in prochaines(taille)]
    if not routes:
        raise ValueError('Plus aucune page à écrire : toutes ont une proposition ou une décision.')
    with connecter() as db:
        if db.execute("SELECT 1 FROM contenu_lot WHERE statut='en_cours'").fetchone():
            raise ValueError('Nina écrit déjà un lot : attendez qu’il se termine.')
        ident = uuid.uuid4().hex[:10]
        db.execute('INSERT INTO contenu_lot(id, routes, statut, debut) VALUES(?,?,?,?)', (ident, json.dumps(routes), 'en_cours', maintenant()))
    fil = threading.Thread(target=_traiter, args=(ident, routes, appeler), daemon=True);fil.start()
    if attendre:
        fil.join()
    return ident


def _traiter(ident, routes, appeler):
    with VERROU:
        try:
            propositions, usage = rediger(routes, appeler)
            enregistrer(ident, propositions)
            valeurs = ('fait', json.dumps(usage), None)
        except Exception as exc:
            valeurs = ('echec', None, type(exc).__name__ + ' : ' + str(exc)[:300])
        with connecter() as db:
            db.execute('UPDATE contenu_lot SET statut=?, usage=?, erreur=?, fin=? WHERE id=?', (*valeurs, maintenant(), ident))


def interrompre_anciens(minutes=20):
    with connecter() as db:
        for l in db.execute("SELECT id, debut FROM contenu_lot WHERE statut='en_cours'").fetchall():
            if (datetime.now(timezone.utc) - datetime.fromisoformat(l['debut'])).total_seconds() > minutes * 60 and not VERROU.locked():
                db.execute("UPDATE contenu_lot SET statut='echec', erreur='interrompu (portail redémarré ?)', fin=? WHERE id=?", (maintenant(), l['id']))


def lire_faq(texte):
    """« Q : … / R : … » (format d'édition de l'onglet) → liste de questions."""
    faq, q = [], None
    for ligne in (texte or '').splitlines():
        ligne = ligne.strip()
        if ligne[:2].upper() == 'Q:' or ligne[:3].upper() == 'Q :':
            q = ligne.split(':', 1)[1].strip()
        elif (ligne[:2].upper() == 'R:' or ligne[:3].upper() == 'R :') and q:
            faq.append({'question': q, 'reponse': ligne.split(':', 1)[1].strip()});q = None
    return faq


def valider(route, contenu=None, chemin=None, note=None):
    """Votre version devient la décision « contenu » du cerveau (exportée vers le site)."""
    with connecter(chemin) as db:
        s = db.execute('SELECT * FROM contenu_page WHERE route=?', (route,)).fetchone()
    if not s:
        raise ValueError('Page inconnue dans les contenus.')
    c = contenu if contenu is not None else json.loads(s['contenu'])
    if not (c.get('chapo') or any(t.get('texte') for t in c.get('textes', [])) or c.get('faq')):
        raise ValueError('Rien à valider : la page est vide.')
    jour = datetime.now().date().isoformat()
    referentiel.decider('contenu', route, c, note or f"Validé par l'utilisateur le {jour} (textes de Nina, onglet Contenus).", chemin or cerveau.BASE)
    with connecter(chemin) as db:
        db.execute("UPDATE contenu_page SET statut='valide', validee=?, decide_le=?, remarque=NULL WHERE route=?",
                   (json.dumps(c, ensure_ascii=False), maintenant(), route))
        # Les variantes absorbées à ce jour sont réputées traitées par la version validée, même accordées autrement que
        # mot pour mot : la page ne repart pas chez Nina pour elles, seulement pour une variante arrivée depuis.
        db.executemany('INSERT OR IGNORE INTO contenu_variante_traitee(route, cle, le) VALUES(?,?,?)',
                       [(route, cle(v['texte']), maintenant()) for v in redaction_seo.fiche(route, chemin)['variantes_placees'] if v['emplacement'] == VARIANTE_FUSIONNEE])


def refuser(route, remarque, chemin=None):
    remarque = ' '.join(str(remarque or '').split())[:600]
    if len(remarque) < 4:
        raise ValueError('Dites ce qui ne va pas : Nina reprendra la page avec votre remarque.')
    with connecter(chemin) as db:
        s = db.execute('SELECT statut FROM contenu_page WHERE route=?', (route,)).fetchone()
        if not s:
            raise ValueError('Page inconnue dans les contenus.')
        if s['statut'] == 'valide':
            raise ValueError('Cette page est déjà validée.')
        db.execute("UPDATE contenu_page SET statut='a_reprendre', remarque=?, decide_le=? WHERE route=?", (remarque, maintenant(), route))


def vue(chemin=None):
    """L'onglet « Contenus » : bilan, lots, propositions avec brief et contrôles."""
    if chemin is None:
        interrompre_anciens()
    ctx = contexte(chemin);pages = ctx['pages']
    with connecter(chemin) as db:
        suivies = [dict(r) for r in db.execute('SELECT * FROM contenu_page')]
        lots = [dict(r) for r in db.execute('SELECT * FROM contenu_lot ORDER BY debut DESC LIMIT 8')]
        usages = [json.loads(r[0]) for r in db.execute('SELECT usage FROM contenu_lot WHERE usage IS NOT NULL')]
    reference = '\n'.join(o.consignes_utilisateur(chemin))
    textes = {s['route']: bardeaux(texte_complet(json.loads(s['validee'] or s['contenu']))) for s in suivies}
    propositions = []
    for s in suivies:
        p = pages.get(s['route'])
        if not p:
            continue
        s['contenu'] = json.loads(s['contenu']);s['validee'] = json.loads(s['validee']) if s['validee'] else None
        s['precedentes'] = json.loads(s['precedentes']);s['page'] = p;s['ancre'] = redaction_seo.ancre(s['route'])
        s['principale'] = p['niveau'] in PRINCIPAUX
        s['controles'] = []
        if s['statut'] != 'valide':
            b = brief(s['route'], chemin, ctx)
            s['controles'] = controles(b, s['contenu'], {r: x for r, x in textes.items() if r != s['route']}, json.dumps(b, ensure_ascii=False, default=str) + '\n' + reference)
            s['liens_permis'] = b['liens_permis']
        s['faq_texte'] = '\n\n'.join(f"Q : {q['question']}\nR : {q['reponse']}" for q in (s['validee'] or s['contenu']).get('faq', []))
        s['mots'] = mots(texte_complet(s['validee'] or s['contenu']))
        propositions.append(s)
    for l in lots:
        l['routes'] = json.loads(l['routes']);u = json.loads(l['usage']) if l['usage'] else {}
        l['tokens'] = (u.get('input_tokens') or 0) + (u.get('output_tokens') or 0)
    ordre = {'propose': 0, 'a_reprendre': 1, ENRICHIR: 1, 'valide': 2}
    propositions.sort(key=lambda s: (ordre.get(s['statut'], 3), not s['principale'], not s['echantillon'], bool(s['controles']), redaction_seo.priorite(s['page'])))
    suivies_routes = {s['route'] for s in propositions}
    groupables = [s['route'] for s in propositions if s['statut'] == 'propose' and not s['principale'] and not s['echantillon'] and not s['controles']]
    return {'propositions': propositions, 'lots': lots, 'en_cours': next((l for l in lots if l['statut'] == 'en_cours'), None),
            'prochaines': prochaines(chemin=chemin, pages=list(pages.values())), 'groupables': groupables,
            'bilan': {'pages': len(pages), 'propose': sum(1 for s in propositions if s['statut'] == 'propose'),
                      'a_reprendre': sum(1 for s in propositions if s['statut'] == 'a_reprendre'),
                      'a_enrichir': sum(1 for s in propositions if s['statut'] == ENRICHIR), 'valide': sum(1 for s in propositions if s['statut'] == 'valide'),
                      'a_ecrire': sum(1 for r in pages if r not in suivies_routes),
                      'tokens': sum((u.get('input_tokens') or 0) + (u.get('output_tokens') or 0) for u in usages),
                      'mots_valides': sum(s['mots'] for s in propositions if s['statut'] == 'valide')}}


def valider_groupe(routes, chemin=None):
    """Validation groupée (pages secondaires sans alerte, hors échantillon) : chacune devient décision, comme une par une."""
    v = vue(chemin);permis = set(v['groupables'])
    faites = 0
    for r in routes:
        if r in permis:
            valider(r, chemin=chemin, note=f"Validé en groupe par l'utilisateur le {datetime.now().date().isoformat()} (sans alerte des contrôles, onglet Contenus).");faites += 1
    return faites


# ---------------------------------------------------------------------------------------------- Depuis l'éditeur de page
# « Demander à Nina » dans l'éditeur (23 novembre 2026) : une proposition pour une page, avec la consigne de l'utilisateur et
# les textes en cours (non enregistrés compris). Rien n'est écrit : l'éditeur remplit les champs, l'utilisateur relit et
# enregistre. Mêmes règles de vérité et mêmes contrôles que les lots.
PORTEES = {'vides': 'Seulement les blocs vides', 'tout': 'Toute la page'}
CONSIGNE_EDITEUR = """
## Demande faite depuis l'éditeur de page (elle s'ajoute à tout ce qui précède)
- « texte_actuel » : les textes de la page tels qu'ils sont dans l'éditeur en ce moment.
- Portée « vides » : écris seulement les blocs vides de « texte_actuel » (chapô vide, texte vide, aucune question) ; pour un
  bloc déjà écrit, renvoie son texte actuel à l'identique.
- Portée « tout » : propose une version complète de la page ; garde ce qui est juste et se lit bien dans « texte_actuel ».
- « demande_utilisateur » : la consigne de l'utilisateur (ton, angle, longueur, sujet à aborder…). Suis-la, sauf si elle
  demande un fait absent des briefs : dans ce cas, écris sans ce fait et dis-le dans « pourquoi ». Elle ne lève aucune
  règle de vérité.
"""


def _vide(c, cle):
    if cle == 'chapo':
        return not (c.get('chapo') or '').strip()
    if cle == 'faq':
        return not c.get('faq')
    return not next((t['texte'] for t in c.get('textes', []) if t['titre'] == cle and (t.get('texte') or '').strip()), '')


def proposer_page(route, demande='', portee='vides', actuel=None, appeler=None, chemin=None):
    """La proposition de Nina pour une page de l'éditeur : {chapo, textes, faq, pourquoi, remplis, controles, usage}."""
    route = referentiel.route(route)
    if portee not in PORTEES:
        raise ValueError('Portée inconnue.')
    ctx = contexte(chemin)
    if route not in ctx['pages']:
        raise ValueError('Nina ne rédige pas ce type de page ici (fiche produit, page juridique ou page non publiée).')
    b = brief(route, chemin, ctx)
    actuel = actuel if actuel is not None else contenu_en_ligne(route, chemin)
    actuel = {'chapo': actuel.get('chapo') or '', 'textes': [t for t in actuel.get('textes', []) if t.get('titre')], 'faq': actuel.get('faq') or []}
    b.update(texte_actuel=actuel, portee=portee, demande_utilisateur=(demande or '').strip()[:1500] or 'aucune')
    attendu = BLOCS[b['gabarit']]
    cles = (['chapo'] if attendu['chapo'] else []) + list(attendu['textes']) + (['faq'] if attendu['faq'] else [])
    if portee == 'vides' and not any(_vide(actuel, k) for k in cles):
        raise ValueError('Tous les blocs de la page sont déjà écrits : choisissez « Toute la page » pour une nouvelle version.')
    appeler = appeler or (lambda texte: nina.appeler_codex(texte, FORMAT))
    ident = 'editeur-' + uuid.uuid4().hex[:10]
    with connecter(chemin) as db:
        db.execute('INSERT INTO contenu_lot(id, routes, statut, debut) VALUES(?,?,?,?)', (ident, json.dumps([route]), 'en_cours', maintenant()))
    try:
        brut, usage = appeler(consigne([b], chemin) + CONSIGNE_EDITEUR)
        rendue = next((x for x in brut.get('pages', []) if (x.get('route') or '').strip() == route), None) or (brut.get('pages') or [None])[0]
        if not rendue:
            raise ValueError('Nina n’a rendu aucune proposition.')
        c = nettoyer(rendue, b)
    except Exception as exc:
        with connecter(chemin) as db:
            db.execute('UPDATE contenu_lot SET statut=?, erreur=?, fin=? WHERE id=?', ('echec', type(exc).__name__ + ' : ' + str(exc)[:300], maintenant(), ident))
        raise
    with connecter(chemin) as db:
        db.execute('UPDATE contenu_lot SET statut=?, usage=?, fin=? WHERE id=?', ('fait', json.dumps(usage), maintenant(), ident))
    if portee == 'vides':  # ce qui est déjà écrit reste tel quel, quoi que le modèle ait rendu
        if not _vide(actuel, 'chapo'):
            c['chapo'] = actuel['chapo']
        ecrits = {t['titre']: t['texte'] for t in actuel['textes'] if (t.get('texte') or '').strip()}
        c['textes'] = [{'titre': t['titre'], 'texte': ecrits.get(t['titre'], t['texte'])} for t in c['textes']]
        if not _vide(actuel, 'faq'):
            c['faq'] = actuel['faq']
    remplis = [k for k in cles if (portee == 'tout' or _vide(actuel, k)) and not _vide(c, k)]
    reference = json.dumps(b, ensure_ascii=False, default=str) + '\n' + '\n'.join(o.consignes_utilisateur(chemin))
    with connecter(chemin) as db:
        autres = {r['route']: bardeaux(texte_complet(json.loads(r['validee'] or r['contenu']))) for r in db.execute('SELECT route, contenu, validee FROM contenu_page WHERE route != ?', (route,))}
    return {**c, 'pourquoi': ' '.join((rendue.get('pourquoi') or '').split()), 'remplis': remplis,
            'controles': controles(b, c, autres, reference), 'usage': usage}
