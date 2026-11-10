"""Rédaction des pages du nouveau site par Nina : H1 manquants, title et meta descriptions, par lots, validés par l'utilisateur.

Décisions de l'utilisateur du 10 novembre 2026 : les H1 existants restent tels quels (seuls les manquants sont rédigés) ;
seules les promesses validées (consigne « promesses_autorisees ») peuvent être écrites ; la relecture se fait dans l'onglet
« Rédaction » du Cerveau SEO.

1. `prochaines` : les pages au lancement encore à rédiger, par priorité : refusées d'abord, puis l'architecture principale
   (accueil, piliers, catégories), puis les sous-pages ; porte « À terre » et phase 1 d'abord, volume décroissant.
2. `fiche` : ce que le cerveau sait de chaque page, sans modèle (mot-clé, variantes placées, parent, enfants, gabarit,
   ancien site, Search Console, concurrents classés).
3. Un appel Codex isolé, le même moteur fermé que « Demander à Nina », rend une proposition par page, au format imposé.
4. `controles` : longueurs du cahier, mot-clé, orthographe, unicité, chiffres absents des données ; indicatifs, sans modèle.
5. `valider` : seule votre validation écrit les décisions « h1 », « title » et « description » du cerveau ; un refus motivé
   renvoie la page à Nina avec votre remarque (3 propositions au plus, ensuite vous la rédigez vous-même).
"""
from datetime import datetime, timezone
import json
import re
import threading
import uuid

from coordination import cerveau, nina, outils_seo as o, plan_site, referentiel
from coordination.referentiel import cle

TAILLE = 10
MAX_PROPOSITIONS = 3
TITLE, DESCRIPTION, H1_MAX = (50, 60), (140, 160), 70
NIVEAUX = ('Accueil', 'Pilier', 'Catégorie', 'Sous-page', 'Sous-sous-page', 'Page')
# L'architecture principale (décision du 10 novembre) : rédigée en premier, avant les sous-pages.
PRINCIPAUX = ('Accueil', 'Pilier', 'Catégorie')
# Formes fautives que la recette du site signale aussi (scripts/recette.mjs) : on ne recopie jamais la faute.
FAUTES = [re.compile(r'\b(apero|aperitifs?|dejeuner|seminaire|reveillon|noel|dinatoire)\b', re.I), re.compile(r'(^|\s)a domicile\b', re.I),
          re.compile(r'\b(nice|cannes|monaco|mougins|antibes)\b')]
VERROU = threading.Lock()
TABLES = '''
CREATE TABLE IF NOT EXISTS redaction_page(route TEXT PRIMARY KEY, lot TEXT NOT NULL, statut TEXT NOT NULL, h1 TEXT, title TEXT, description TEXT, pourquoi TEXT,
  propose_le TEXT NOT NULL, remarque TEXT, validee TEXT, decide_le TEXT, precedentes TEXT NOT NULL DEFAULT '[]');
CREATE TABLE IF NOT EXISTS redaction_lot(id TEXT PRIMARY KEY, routes TEXT NOT NULL, statut TEXT NOT NULL, debut TEXT NOT NULL, fin TEXT, usage TEXT, erreur TEXT);
'''
FORMAT = {'type': 'object', 'additionalProperties': False, 'required': ['pages'], 'properties': {'pages': {'type': 'array', 'items': {
    'type': 'object', 'additionalProperties': False, 'required': ['route', 'h1', 'title', 'description', 'pourquoi'],
    'properties': {'route': {'type': 'string'}, 'h1': {'type': 'string'}, 'title': {'type': 'string'}, 'description': {'type': 'string'}, 'pourquoi': {'type': 'string'}}}}}}


def connecter(chemin=None):
    db = cerveau.connecter(chemin or cerveau.BASE);db.executescript(TABLES)  # BASE lue à l'appel : les tests la remplacent
    return db


def maintenant():
    return datetime.now(timezone.utc).isoformat()


def _lignes(db, requete, *parametres):
    try:
        return [dict(r) for r in db.execute(requete, parametres)]
    except Exception:  # table absente (Search Console non branchée, base de test) : la fiche reste possible sans elle
        return []


def pages_au_lancement(chemin=None):
    """Les pages publiées au lancement, porte et phase héritées du parent (comme dans seo/plan.json), avec leur volume."""
    with connecter(chemin) as db:
        volumes = dict(db.execute('SELECT route, volume FROM ref_page').fetchall())
    return [{**p, 'volume': volumes.get(p['route'])} for p in plan_site.export(chemin)['pages'] if p['au_lancement']]


def priorite(p):
    return (p['niveau'] not in PRINCIPAUX, p['niveau'] != 'Accueil', p['porte'] != 'À terre', p['phase'] != 'Phase 1', p['phase'], NIVEAUX.index(p['niveau']) if p['niveau'] in NIVEAUX else len(NIVEAUX), -(p['volume'] or 0), p['route'])


def manque(p):
    return not (p['h1'] and p['title'] and p['description'])


def prochaines(taille=TAILLE, chemin=None, pages=None):
    """Les pages du prochain lot : celles que vous avez refusées d'abord, puis les pages à rédiger par priorité."""
    with connecter(chemin) as db:
        suivies = {r['route']: r for r in _lignes(db, 'SELECT route, statut, precedentes FROM redaction_page')}
    a_reprendre, nouvelles = [], []
    for p in sorted(pages if pages is not None else pages_au_lancement(chemin), key=priorite):
        s = suivies.get(p['route'])
        if s is None and manque(p):
            nouvelles.append(p)
        elif s and s['statut'] == 'a_reprendre' and len(json.loads(s['precedentes'])) + 1 < MAX_PROPOSITIONS:
            a_reprendre.append(p)
    lot = a_reprendre + nouvelles
    principales = [p for p in lot if p['niveau'] in PRINCIPAUX]
    if taille < len(principales) <= taille + 3:  # pas de petit lot à part pour les dernières pages principales
        taille = len(principales)
    return lot[:taille]


def fiche(route, chemin=None):
    """Tout ce que le cerveau sait d'une page pour en écrire les balises, sans modèle et sans volume inventé."""
    with connecter(chemin) as db:
        p = dict(db.execute('SELECT * FROM ref_page WHERE route=?', (route,)).fetchone())
        silo = db.execute('SELECT nom FROM ref_silo WHERE id=?', (p['silo'],)).fetchone() if p['silo'] else None
        parent = db.execute('SELECT titre, h1 FROM ref_page WHERE route=?', (p['parent'],)).fetchone() if p['parent'] else None
        mot = db.execute('SELECT texte, volume, kd, intention FROM ref_mot_cle WHERE cle=?', (cle(p['mot_cle']),)).fetchone() if p['mot_cle'] else None
        variantes = _lignes(db, "SELECT m.texte, m.volume, pl.emplacement FROM ref_placement pl JOIN ref_mot_cle m ON m.cle=pl.cle "
                                "WHERE pl.route=? AND pl.statut='actif' AND pl.cle != ? ORDER BY m.volume DESC LIMIT 8", route, cle(p['mot_cle']))
        enfants = [r['titre'] for r in _lignes(db, "SELECT titre FROM ref_page WHERE parent=? AND statut='a_construire' ORDER BY volume DESC LIMIT 12", route)]
        anciennes = [r for r in (route, p['ancienne_route']) if r]
        marques = ','.join('?' * len(anciennes))
        ancien_site = _lignes(db, f"SELECT url, titre AS title, description FROM ref_audit_page WHERE route IN ({marques}) AND coalesce(titre, '') != '' LIMIT 2", *anciennes)
        requetes = _lignes(db, f'SELECT requete, sum(clics) AS clics, sum(impressions) AS impressions, round(avg(position), 1) AS position FROM gsc_ligne '
                               f'WHERE route IN ({marques}) GROUP BY requete ORDER BY impressions DESC LIMIT 8', *anciennes)
        concurrents = _lignes(db, 'SELECT domaine, position FROM ref_position WHERE cle=? AND position IS NOT NULL ORDER BY position LIMIT 3', cle(p['mot_cle'])) if p['mot_cle'] else []
    return {'route': route, 'langue': 'en' if route.startswith('/en/') else 'fr', 'titre': p['titre'], 'niveau': p['niveau'], 'gabarit': p['gabarit'],
            'silo': silo['nom'] if silo else None, 'parent': dict(parent) if parent else None, 'bouton': p['bouton'],
            'h1': p['h1'] or 'à rédiger', 'mot_cle_principal': dict(mot) if mot else ({'texte': p['mot_cle']} if p['mot_cle'] else None),
            'variantes_placees': variantes, 'enfants': enfants, 'ancien_site': ancien_site, 'search_console': requetes, 'concurrents_classes': concurrents}


def consigne(fiches, chemin=None):
    profil = nina.PROFIL.read_text() if nina.PROFIL.is_file() else ''
    decisions = '\n'.join('- ' + t for t in o.consignes_utilisateur(chemin)) or '- aucune'
    with connecter(chemin) as db:
        gabarits = {r['nom']: r['blocs'] for r in db.execute('SELECT nom, blocs FROM ref_gabarit')}
    blocs = '\n'.join(f'- {g} : {gabarits[g]}' for g in sorted({f['gabarit'] for f in fiches if f['gabarit'] in gabarits}))
    return f'''Tu es Nina, experte SEO de La Belle Table (traiteur haut de gamme, de Monaco à Saint-Tropez). Tu rédiges les balises de {len(fiches)} pages du nouveau site.

{profil}

## Règles du cahier des charges SEO (elles font foi)
- « title » : unique sur le site, {TITLE[0]} à {TITLE[1]} caractères, mot-clé principal au début dans sa forme correcte (accents), suivi de « | La Belle Table » si la place le permet.
- « description » (meta description) : unique, {DESCRIPTION[0]} à {DESCRIPTION[1]} caractères, dit ce que la page propose et invite à l'action, d'après le bouton de la page (commander, demander un devis, prendre rendez-vous).
- « h1 » : seulement si la fiche indique « à rédiger » ; sinon rends une chaîne vide (le H1 existant est gardé). Un H1 rédigé contient le mot-clé principal dans sa forme correcte, se lit naturellement, diffère du title et compte {H1_MAX} caractères au plus.
- Pages dont la langue est « en » : title, description et H1 en anglais.
- Une variante placée peut entrer dans la description si elle s'y lit naturellement ; jamais d'accumulation de mots-clés.
- Chaque page se distingue de son parent et des autres pages du lot : pas deux title ni deux descriptions proches.
- Uniquement les promesses autorisées par la décision ci-dessous ; aucun chiffre ni aucune promesse absents de la fiche ou de ces promesses.
- « pourquoi » : une phrase, en français : mot-clé visé, variante reprise, donnée qui a guidé le choix (Search Console, ancien site, enfants…).
- Une fiche avec « refus » contient ta proposition précédente et la remarque du responsable : corrige d'abord ce qu'elle dit.
- Rends une entrée par page, avec sa route exacte.

## Décisions de l'utilisateur (elles font foi, applique-les sans les discuter)
{decisions}

## Gabarits des pages du lot
{blocs or '- aucun'}

## Fiches des pages (cerveau SEO)
{json.dumps(fiches, ensure_ascii=False, indent=1, default=str)}
'''


def controles(fiche_page, h1, title, description, autres, reference):
    """Contrôles indicatifs, sans modèle. `autres` : {'title': set, 'description': set} des autres pages ; `reference` : texte des données."""
    alertes = []
    mot = (fiche_page.get('mot_cle_principal') or {}).get('texte')
    if not TITLE[0] <= len(title) <= TITLE[1]:
        alertes.append(f'title : {len(title)} caractères (cahier : {TITLE[0]} à {TITLE[1]})')
    if mot and not cle(title).startswith(cle(mot)):
        alertes.append(f'title : le mot-clé « {mot} » n’est pas au début')
    if not DESCRIPTION[0] <= len(description) <= DESCRIPTION[1]:
        alertes.append(f'description : {len(description)} caractères (cahier : {DESCRIPTION[0]} à {DESCRIPTION[1]})')
    if h1:
        if len(h1) > H1_MAX:
            alertes.append(f'H1 : {len(h1)} caractères ({H1_MAX} au plus)')
        if mot and cle(mot) not in cle(h1):
            alertes.append(f'H1 : le mot-clé « {mot} » n’y figure pas')
    if fiche_page.get('langue') == 'fr':
        for nom, texte in (('H1', h1), ('title', title), ('description', description)):
            fautes = sorted({m.group(0).strip() for f in FAUTES for m in f.finditer(texte or '')})
            if fautes:
                alertes.append(f'{nom} : orthographe à vérifier ({", ".join(fautes)})')
    if title and cle(title) in autres['title']:
        alertes.append('title : déjà utilisé par une autre page')
    if description and cle(description) in autres['description']:
        alertes.append('description : déjà utilisée par une autre page')
    douteux = nina.chiffres_non_retrouves(' '.join((h1, title, description)), reference)
    if douteux:
        alertes.append('chiffre absent des données et des promesses : ' + ', '.join(douteux))
    return alertes


def rediger(routes, appeler=None, chemin=None):
    """Un lot rédigé par Nina : propositions par route et consommation. N'écrit rien dans le cerveau."""
    appeler = appeler or (lambda texte: nina.appeler_codex(texte, FORMAT))
    with connecter(chemin) as db:
        suivies = {r['route']: r for r in _lignes(db, 'SELECT * FROM redaction_page')}
    fiches = []
    for r in routes:
        f = fiche(r, chemin)
        s = suivies.get(r)
        if s and s['statut'] == 'a_reprendre':
            f['refus'] = {'h1': s['h1'], 'title': s['title'], 'description': s['description'], 'remarque': s['remarque']}
        fiches.append(f)
    brut, usage = appeler(consigne(fiches, chemin))
    rendues = {(e.get('route') or '').strip(): e for e in brut.get('pages', [])}
    return {f['route']: {k: ' '.join(str(rendues.get(f['route'], {}).get(k) or '').split()) for k in ('h1', 'title', 'description', 'pourquoi')} for f in fiches}, usage


def enregistrer(lot, propositions, chemin=None):
    """Les propositions rendues entrent comme « proposées » ; la précédente (refusée) rejoint l'historique de la page."""
    with connecter(chemin) as db:
        for r, p in propositions.items():
            if not p['title'] and not p['description']:
                continue  # page oubliée par Nina : elle reste dans les prochaines
            avant = db.execute('SELECT * FROM redaction_page WHERE route=?', (r,)).fetchone()
            precedentes = json.loads(avant['precedentes']) if avant else []
            if avant:
                precedentes.append({k: avant[k] for k in ('h1', 'title', 'description', 'pourquoi', 'propose_le', 'remarque')})
            db.execute('INSERT OR REPLACE INTO redaction_page(route, lot, statut, h1, title, description, pourquoi, propose_le, precedentes) VALUES(?,?,?,?,?,?,?,?,?)',
                       (r, lot, 'propose', p['h1'] or None, p['title'], p['description'], p['pourquoi'], maintenant(), json.dumps(precedentes, ensure_ascii=False)))


def lancer(taille=TAILLE, appeler=None, attendre=False):
    """Lance la rédaction du prochain lot en arrière-plan ; un lot à la fois, pour ménager le quota."""
    routes = [p['route'] for p in prochaines(taille)]
    if not routes:
        raise ValueError('Plus aucune page à rédiger : toutes ont une proposition ou une décision.')
    with connecter() as db:
        if db.execute("SELECT 1 FROM redaction_lot WHERE statut='en_cours'").fetchone():
            raise ValueError('Nina rédige déjà un lot : attendez qu’il se termine.')
        ident = uuid.uuid4().hex[:10]
        db.execute("INSERT INTO redaction_lot(id, routes, statut, debut) VALUES(?,?,?,?)", (ident, json.dumps(routes), 'en_cours', maintenant()))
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
        except Exception as exc:  # l'erreur est montrée telle quelle ; les pages restent à rédiger
            valeurs = ('echec', None, type(exc).__name__ + ' : ' + str(exc)[:300])
        with connecter() as db:
            db.execute('UPDATE redaction_lot SET statut=?, usage=?, erreur=?, fin=? WHERE id=?', (*valeurs, maintenant(), ident))


def interrompre_anciens(minutes=20):
    """Un lot resté « en cours » après un redémarrage du portail est marqué en échec : ses pages restent à rédiger."""
    with connecter() as db:
        for l in db.execute("SELECT id, debut FROM redaction_lot WHERE statut='en_cours'").fetchall():
            if (datetime.now(timezone.utc) - datetime.fromisoformat(l['debut'])).total_seconds() > minutes * 60 and not VERROU.locked():
                db.execute("UPDATE redaction_lot SET statut='echec', erreur='interrompu (portail redémarré ?)', fin=? WHERE id=?", (maintenant(), l['id']))


def _texte(valeur, nom, maximum=320):
    v = ' '.join(str(valeur or '').split())
    if len(v) > maximum:
        raise ValueError(f'{nom} : {maximum} caractères au plus.')
    return v


def valider(route, h1='', title='', description='', chemin=None):
    """Votre version (proposition de Nina, corrigée ou non) devient décision du cerveau, et s'applique tout de suite."""
    with connecter(chemin) as db:
        s = db.execute('SELECT * FROM redaction_page WHERE route=?', (route,)).fetchone()
        page = db.execute('SELECT h1 FROM ref_page WHERE route=?', (route,)).fetchone()
    if not s or not page:
        raise ValueError('Page inconnue dans la rédaction.')
    title, description, h1 = _texte(title, 'title', 120), _texte(description, 'description', 320), _texte(h1, 'H1', 160)
    if not title or not description:
        raise ValueError('Le title et la description sont nécessaires pour valider.')
    garde_h1 = bool(page['h1']) and not (s['validee'] and json.loads(s['validee']).get('h1'))  # H1 existant : gardé (décision du 10 novembre)
    if not garde_h1 and not h1:
        raise ValueError('Cette page n’a pas de H1 : il est nécessaire pour valider.')
    jour = datetime.now().date().isoformat()
    note = f"Validé par l'utilisateur le {jour} (proposition de Nina, onglet Rédaction)."
    champs = {'title': title, 'description': description, **({} if garde_h1 else {'h1': h1})}
    for genre, valeur in champs.items():
        referentiel.decider(genre, route, valeur, note, chemin or cerveau.BASE)
    with connecter(chemin) as db:
        for genre, valeur in champs.items():  # comme referentiel._contenus, sans attendre la prochaine reconstruction
            db.execute(f'UPDATE ref_page SET {referentiel.CONTENUS[genre]}=? WHERE route=?', (valeur, route))
        db.execute("UPDATE redaction_page SET statut='valide', validee=?, decide_le=?, remarque=NULL WHERE route=?",
                   (json.dumps({**champs, 'le': maintenant()}, ensure_ascii=False), maintenant(), route))


def refuser(route, remarque, chemin=None):
    """Un refus motivé renvoie la page à Nina, avec votre remarque, au prochain lot."""
    remarque = _texte(remarque, 'remarque', 500)
    if len(remarque) < 4:
        raise ValueError('Dites ce qui ne va pas : Nina reprendra la page avec votre remarque.')
    with connecter(chemin) as db:
        s = db.execute('SELECT statut FROM redaction_page WHERE route=?', (route,)).fetchone()
        if not s:
            raise ValueError('Page inconnue dans la rédaction.')
        if s['statut'] == 'valide':
            raise ValueError('Cette page est déjà validée.')
        db.execute("UPDATE redaction_page SET statut='a_reprendre', remarque=?, decide_le=? WHERE route=?", (remarque, maintenant(), route))


def ancre(route):
    """L'identifiant HTML d'une page dans l'onglet (le même que celui du retour après une décision)."""
    return ''.join(c if c.isalnum() else '-' for c in route).strip('-')


def vue(chemin=None):
    """L'onglet « Rédaction » : bilan, lot en cours, propositions à relire (avec fiche et contrôles), pages validées."""
    if chemin is None:
        interrompre_anciens()
    pages = {p['route']: p for p in pages_au_lancement(chemin)}
    with connecter(chemin) as db:
        suivies = [dict(r) for r in db.execute('SELECT * FROM redaction_page')]
        lots = [dict(r) for r in db.execute('SELECT * FROM redaction_lot ORDER BY debut DESC LIMIT 8')]
        usages = [json.loads(r[0]) for r in db.execute('SELECT usage FROM redaction_lot WHERE usage IS NOT NULL')]
    # Unicité : sur les valeurs du cerveau et les propositions encore ouvertes.
    valeurs = {r: {'title': p['title'], 'description': p['description']} for r, p in pages.items()}
    for s in suivies:
        if s['statut'] == 'propose':
            valeurs[s['route']] = {'title': s['title'], 'description': s['description']}
    reference = '\n'.join(o.consignes_utilisateur(chemin))
    propositions = []
    for s in suivies:
        p = pages.get(s['route'])
        if not p:
            continue
        s['precedentes'] = json.loads(s['precedentes']);s['validee'] = json.loads(s['validee']) if s['validee'] else None
        s['page'] = p;s['ancre'] = ancre(s['route']);s['h1_existant'] = p['h1'] if not (s['validee'] and s['validee'].get('h1')) else None
        if s['statut'] == 'propose':
            f = fiche(s['route'], chemin)
            autres = {k: {cle(v[k]) for r, v in valeurs.items() if r != s['route'] and v[k]} for k in ('title', 'description')}
            s['controles'] = controles(f, s['h1'] or '', s['title'] or '', s['description'] or '', autres, json.dumps(f, ensure_ascii=False, default=str) + '\n' + reference)
            s['fiche'] = f
        propositions.append(s)
    for l in lots:
        l['routes'] = json.loads(l['routes']);u = json.loads(l['usage']) if l['usage'] else {}
        l['tokens'] = (u.get('input_tokens') or 0) + (u.get('output_tokens') or 0)
    ordre = {'propose': 0, 'a_reprendre': 1, 'valide': 2}
    propositions.sort(key=lambda s: (ordre.get(s['statut'], 3), priorite(s['page'])))
    compte = {k: sum(1 for s in propositions if s['statut'] == k) for k in ordre}
    suivies_routes = {s['route'] for s in propositions}
    return {'propositions': propositions, 'lots': lots, 'en_cours': next((l for l in lots if l['statut'] == 'en_cours'), None),
            'prochaines': prochaines(chemin=chemin, pages=list(pages.values())), 'bilan': {'au_lancement': len(pages), **compte,
            'a_rediger': sum(1 for r, p in pages.items() if manque(p) and r not in suivies_routes),
            'completes': sum(1 for p in pages.values() if not manque(p)), 'tokens': sum((u.get('input_tokens') or 0) + (u.get('output_tokens') or 0) for u in usages)},
            'limites': {'title': TITLE, 'description': DESCRIPTION, 'h1': H1_MAX}}
