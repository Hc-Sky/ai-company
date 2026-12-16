"""Images des articles de l'ERP : chaque aliment ou boisson créé dans l'ERP reçoit son image, sans validation humaine.

Décision de l'utilisateur du 16 décembre 2026. L'ERP (Clément) appelle `POST /api/images-erp` quand un article est
créé ou modifié (contrat : `docs/IMAGES_ERP.md`). L'Atelier répond tout de suite avec l'adresse de l'image, la génère
avec le modèle d'image d'OpenAI (réaliste, détourée sur fond transparent, même style pour toute la série) et la dépose
dans le bucket Cloudflare R2, où l'ERP vient la chercher. Les générations passent une à une dans une file. Aucune lecture
régulière de l'ERP ; le bouton « Rattraper » de la page `/images-erp` le lit une fois (lecture seule) pour les articles
créés avant le branchement. L'Atelier n'écrit jamais dans les schémas de l'ERP.

Dans R2 : `erp/<source>/<id>.webp` (adresse stable, que l'ERP peut construire seul à partir de l'id de l'article) et
`erp/index.json` (toutes les images, avec leur version, pour casser le cache avec `?v=`).

Réglages dans `.env.images` (hors Git, jamais affichés) : OPENAI_API_KEY, R2_ACCOUNT_ID, R2_ACCESS_KEY_ID,
R2_SECRET_ACCESS_KEY, R2_BUCKET, IMAGES_HOOK_SECRET (jeton que l'ERP envoie), R2_URL_PUBLIQUE (facultatif : domaine
public du bucket), IMAGES_MODELE, IMAGES_QUALITE, IMAGES_PLAFOND_JOUR. Sans clé, rien n'est généré et la page dit ce qui
manque.

Garde-fous de coût : plafond d'images par jour et par passage, trois échecs au plus pour une même fiche (une fiche
modifiée ou « Regénérer » relance). Images de style facultatives dans `.runtime/images-erp/references/` : jointes à
chaque demande pour garder la même lumière, le même angle et le même cadrage.
"""
from base64 import b64decode
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import hashlib
import hmac
import json
from pathlib import Path
import queue
import re
import sqlite3
import threading
import time
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
ENV = ROOT / '.env.images'
DOSSIER = ROOT / '.runtime/images-erp'
BASE = DOSSIER / 'images.sqlite'
FICHIERS = DOSSIER / 'fichiers'
REFERENCES = DOSSIER / 'references'
VERROU = DOSSIER / 'passage.lock'

MODELE = 'gpt-image-2.5-sunburst'  # fond transparent confirmé par la référence de l'API (16 décembre 2026)
QUALITE = 'medium'
TAILLE = '1024x1024'
PLAFOND_JOUR = 40
PAR_PASSAGE = 10
ESSAIS = 3
REFERENCES_MAX = 4
# Tarifs de l'API par million de tokens (developers.openai.com/api/docs/pricing, 16 décembre 2026), en dollars.
TARIFS = {'image_entree': 8.0, 'image_sortie': 30.0, 'texte_entree': 5.0}
CLES = ('OPENAI_API_KEY', 'R2_ACCOUNT_ID', 'R2_ACCESS_KEY_ID', 'R2_SECRET_ACCESS_KEY', 'R2_BUCKET', 'IMAGES_HOOK_SECRET')
GENERATION = CLES[:5]  # ce qu'il faut pour générer et déposer ; le jeton ne sert qu'à l'appel de l'ERP
# Noms acceptés dans l'appel de l'ERP pour dire d'où vient l'article.
ALIAS = {'ingredient': 'ingredients', 'ingredients': 'ingredients', 'item': 'ingredients', 'inventory.items': 'ingredients',
         'produit': 'produits', 'produits': 'produits', 'product': 'produits', 'catalog.products': 'produits'}

# Lecture seule de l'ERP : aliments et boissons de l'inventaire, produits traiteur du catalogue (Sea Toys exclu).
SOURCES = {
    'ingredients': ("select id, reference, name, category::text as categorie, subcategory as sous_categorie, notes as details "
                    "from inventory.items where active and category in ('food', 'beverage') order by id"),
    'produits': ("select id, sku as reference, name, category as categorie, null as sous_categorie, description as details "
                 "from catalog.products where active and business_domain::text = 'catering' order by id"),
}
NOMS_SOURCES = {'ingredients': 'Ingrédient', 'produits': 'Produit'}

STYLE = (
    'Striking, high-end advertising hero shot, realistic studio product photograph of a single subject: {sujet}. '
    'The whole subject is visible and centered, filling about 65% of the frame with an even empty margin on every side, '
    'seen in a three-quarter view from slightly above, with a bold, dynamic and appetizing composition. '
    'Soft diffused light from the upper left with crisp highlights, rich natural colors, sharp focus on the entire subject, fresh and glossy. '
    'Fully transparent background with clean, crisp edges and no stray semi-transparent marks: no backdrop, no surface, no table, '
    'no props, no cast shadow, no text, no added logo, no hands. Natural, irregular surface texture, never a repeated pattern. '
    'Never any container or serving ware: no bowl, plate, dish, pan, tray, board, glass, cup, jar or basket; '
    'only the retail packaging of the product itself (bottle, can, box) may appear. '
    'Show the item as it is usually bought: a fruit or vegetable whole, a drink in its own bottle or can. '
    'Branded products appear with the packaging currently sold in France, with French text on labels.'
)
STYLE_REFERENCES = 'Match exactly the photographic style, lighting, camera angle, framing and scale of the reference images. '


class NonConfigure(RuntimeError):
    pass


def maintenant():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def config(env=None):
    """Les réglages de `.env.images` ; les valeurs ne sortent jamais de ce module (la page ne voit que leur présence)."""
    valeurs = {}
    chemin = Path(env or ENV)
    if chemin.is_file():
        for ligne in chemin.read_text().splitlines():
            cle, _, valeur = ligne.partition('=')
            if cle.strip() and not cle.strip().startswith('#') and valeur.strip():
                valeurs[cle.strip()] = valeur.strip().strip('"\'')
    return valeurs


def manquants(cfg, cles=CLES):
    return [c for c in cles if not cfg.get(c)]


def _entier(cfg, cle, defaut):
    try:
        return max(0, int(cfg.get(cle, defaut)))
    except (TypeError, ValueError):
        return defaut


# --- Registre local (SQLite) ------------------------------------------------------------------------------------------

SCHEMA = '''
create table if not exists articles(source text not null, erp_id integer not null, reference text, nom text not null,
  categorie text, sous_categorie text, details text, empreinte text not null, vu_le text, ignore integer not null default 0,
  force integer not null default 0, primary key(source, erp_id));
create table if not exists images(id integer primary key, source text not null, erp_id integer not null, version integer not null,
  empreinte text not null, statut text not null, prompt text, modele text, qualite text, taille text, references_jointes integer,
  octets integer, tokens_entree integer, tokens_sortie integer, cout_usd real, duree_s real, cle_r2 text, url text, fichier text,
  erreur text, cree_le text not null);
create index if not exists images_article on images(source, erp_id, id);
create table if not exists passages(id integer primary key, debut text not null, fin text, origine text, articles integer,
  nouveaux integer, generees integer, erreurs integer, message text);
create table if not exists appels(id integer primary key, recu_le text not null, source text, erp_id integer, nom text,
  statut text not null, message text);
'''


@contextmanager
def base(chemin=None):
    chemin = Path(chemin or BASE)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    cx = sqlite3.connect(chemin, timeout=30)
    cx.row_factory = sqlite3.Row
    try:
        cx.executescript(SCHEMA)
        yield cx
        cx.commit()
    finally:
        cx.close()


def empreinte(article):
    """Ce qui décrit l'article : un changement de nom ou de catégorie dans l'ERP donne une nouvelle version de l'image."""
    texte = '\x1f'.join(str(article.get(k) or '').strip() for k in ('nom', 'categorie', 'sous_categorie', 'details'))
    return hashlib.sha256(texte.encode()).hexdigest()[:12]


def lire_erp(dsn=None):
    """Les articles de l'ERP, en transaction read only (le pooler de Supabase ignore PGOPTIONS)."""
    import psycopg  # importé à l'usage : l'Atelier tourne sans Supabase
    from psycopg.rows import dict_row
    from coordination import supabase_web
    articles = []
    with psycopg.connect(dsn or supabase_web.adresse('SUPABASE_DB_URL'), connect_timeout=15) as cx:
        with cx.cursor(row_factory=dict_row) as cur:
            cur.execute('set transaction read only')
            for source, requete in SOURCES.items():
                cur.execute(requete)
                for r in cur.fetchall():
                    articles.append({'source': source, 'erp_id': int(r['id']), 'reference': r['reference'], 'nom': r['name'],
                                     'categorie': r['categorie'], 'sous_categorie': r['sous_categorie'],
                                     'details': (r['details'] or '')[:400] or None})
        cx.rollback()
    return articles


def enregistrer_articles(cx, articles, quand):
    """Met à jour le registre ; rend le nombre d'articles vus pour la première fois."""
    nouveaux = 0
    for a in articles:
        e = empreinte(a)
        if cx.execute('select 1 from articles where source=? and erp_id=?', (a['source'], a['erp_id'])).fetchone() is None:
            nouveaux += 1
        cx.execute('''insert into articles(source, erp_id, reference, nom, categorie, sous_categorie, details, empreinte, vu_le)
                      values(?,?,?,?,?,?,?,?,?) on conflict(source, erp_id) do update set reference=excluded.reference,
                      nom=excluded.nom, categorie=excluded.categorie, sous_categorie=excluded.sous_categorie,
                      details=excluded.details, empreinte=excluded.empreinte, vu_le=excluded.vu_le''',
                   (a['source'], a['erp_id'], a.get('reference'), a['nom'], a.get('categorie'), a.get('sous_categorie'),
                    a.get('details'), e, quand))
    return nouveaux


def a_generer(cx):
    """Articles sans image à jour : nouveaux, fiche modifiée ou « Regénérer » demandé ; jamais un article ignoré ni une fiche
    qui a déjà échoué ESSAIS fois."""
    faire = []
    for a in cx.execute('select * from articles where ignore=0 order by vu_le, source, erp_id'):
        dernieres = cx.execute('select statut, empreinte from images where source=? and erp_id=? order by id desc',
                               (a['source'], a['erp_id'])).fetchall()
        a_jour = any(d['statut'] == 'ok' and d['empreinte'] == a['empreinte'] for d in dernieres)
        echecs = 0
        for d in dernieres:  # échecs consécutifs les plus récents sur la fiche actuelle
            if d['statut'] != 'erreur' or d['empreinte'] != a['empreinte']:
                break
            echecs += 1
        if a['force'] or (not a_jour and echecs < ESSAIS):
            faire.append(dict(a))
    return faire


def generees_aujourdhui(cx, quand):
    return cx.execute("select count(*) from images where statut='ok' and substr(cree_le, 1, 10)=?", (quand[:10],)).fetchone()[0]


# --- Génération --------------------------------------------------------------------------------------------------------

def sujet(article):
    nom = article['nom'].strip()
    precisions = [p for p in (article.get('categorie'), article.get('sous_categorie')) if p and p.lower() not in nom.lower()]
    texte = nom + (f' ({", ".join(precisions)})' if precisions else '')
    if article.get('details'):
        texte += f'. Product notes: {article["details"].strip()[:300]}'
    return texte


# Mots qui signalent un aliment transformé : il est alors mis en scène seul, sans contenant.
TRANSFORME = re.compile(
    r"\b(tranch|rondelle|lamelle|d[ée]s\b|cub|bille|quartier|morceau|r[âa]p|[ée]minc|hach|cisel|julienne|brunoise|"
    r"pur[ée]e|coulis|sauce|salade|tartare|carpaccio|guacamole|houmous|hummus|tapenade|marin|cuit|r[ôo]ti|grill|"
    r"[ée]pluch|pel[ée]|press|zest|pr[ée]par|"
    r"slice|sliced|dice|diced|cube|cubed|ball|wedge|chunk|chopped|minced|grated|shredded|julienned|peeled|"
    r"mashed|cooked|roasted|grilled|marinated|dip|spread|salad|prepared)",
    re.IGNORECASE)
CONTENANT = (' This is a prepared, processed food: show only the prepared food itself, free-standing with no container, '
             'in an eye-catching arrangement: slices fanned out or stacked, pieces or balls in a neat sculpted pile with a few '
             'pieces tumbling in mid-air, a sauce, dip or spread as a glossy sculpted swirl. No whole uncut product next to it.')


def transforme(article):
    texte = ' '.join(str(article.get(c) or '') for c in ('nom', 'sous_categorie', 'details'))
    return bool(TRANSFORME.search(texte))


def prompt(article, avec_references=False):
    texte = STYLE.format(sujet=sujet(article)) + (CONTENANT if transforme(article) else '')
    return (STYLE_REFERENCES if avec_references else '') + texte


def references():
    if not REFERENCES.is_dir():
        return []
    return sorted(p for p in REFERENCES.iterdir() if p.suffix.lower() in ('.png', '.webp', '.jpg', '.jpeg'))[:REFERENCES_MAX]


def cout(usage):
    """Coût estimé en dollars à partir des tokens rendus par l'API."""
    usage = usage or {}
    entree = usage.get('input_tokens_details') or {}
    image_in = entree.get('image_tokens') or 0
    texte_in = entree.get('text_tokens', (usage.get('input_tokens') or 0) - image_in)
    sortie = usage.get('output_tokens') or 0
    return round((image_in * TARIFS['image_entree'] + texte_in * TARIFS['texte_entree'] + sortie * TARIFS['image_sortie']) / 1e6, 4)


def generer_openai(texte, cfg, images_style=(), client=None):
    """Une image WebP détourée ; rend (octets, usage). Avec des images de style : /images/edits, sinon /images/generations."""
    import httpx
    client = client or httpx.Client(timeout=180)
    entetes = {'Authorization': f'Bearer {cfg["OPENAI_API_KEY"]}'}
    champs = {'model': cfg.get('IMAGES_MODELE') or MODELE, 'prompt': texte, 'size': TAILLE, 'n': '1',
              'quality': cfg.get('IMAGES_QUALITE') or QUALITE, 'background': 'transparent', 'output_format': 'webp',
              'output_compression': '90'}
    if images_style:
        fichiers = [('image[]', (p.name, p.read_bytes(), 'image/png' if p.suffix.lower() == '.png' else 'image/webp' if p.suffix.lower() == '.webp' else 'image/jpeg')) for p in images_style]
        reponse = client.post('https://api.openai.com/v1/images/edits', headers=entetes, data=champs, files=fichiers)
    else:
        corps = dict(champs, n=1, output_compression=90)
        reponse = client.post('https://api.openai.com/v1/images/generations', headers=entetes, json=corps)
    if reponse.status_code >= 400:
        try:
            message = reponse.json().get('error', {}).get('message') or reponse.text
        except ValueError:
            message = reponse.text
        raise RuntimeError(f'OpenAI {reponse.status_code} : {str(message)[:300]}')
    donnees = reponse.json()
    return b64decode(donnees['data'][0]['b64_json']), donnees.get('usage') or {}


# --- Cloudflare R2 (API S3, signature AWS v4, sans dépendance) ---------------------------------------------------------

def _hmac(cle, texte):
    return hmac.new(cle, texte.encode(), hashlib.sha256).digest()


def signer(methode, hote, chemin, corps, entetes, cle_id, secret, quand, region='auto', service='s3', requete=''):
    """En-têtes signés (AWS Signature Version 4) ; R2 attend la région `auto`."""
    amz = quand.strftime('%Y%m%dT%H%M%SZ')
    jour = amz[:8]
    empreinte_corps = hashlib.sha256(corps).hexdigest()
    signes = {k.lower(): ' '.join(str(v).split()) for k, v in entetes.items()}
    signes.update({'host': hote, 'x-amz-content-sha256': empreinte_corps, 'x-amz-date': amz})
    noms = sorted(signes)
    canonique = '\n'.join([methode, quote(chemin, safe='/-_.~'), requete, ''.join(f'{k}:{signes[k]}\n' for k in noms),
                           ';'.join(noms), empreinte_corps])
    portee = f'{jour}/{region}/{service}/aws4_request'
    a_signer = '\n'.join(['AWS4-HMAC-SHA256', amz, portee, hashlib.sha256(canonique.encode()).hexdigest()])
    cle = _hmac(_hmac(_hmac(_hmac(('AWS4' + secret).encode(), jour), region), service), 'aws4_request')
    signature = hmac.new(cle, a_signer.encode(), hashlib.sha256).hexdigest()
    signes['authorization'] = (f'AWS4-HMAC-SHA256 Credential={cle_id}/{portee}, SignedHeaders={";".join(noms)}, '
                               f'Signature={signature}')
    return signes


def envoyer_r2(cle, corps, type_mime, cfg, client=None, cache='public, max-age=3600'):
    """Dépose un objet dans le bucket ; rend son adresse publique (ou None sans domaine public)."""
    import httpx
    hote = f'{cfg["R2_ACCOUNT_ID"]}.r2.cloudflarestorage.com'
    chemin = f'/{cfg["R2_BUCKET"]}/{cle}'
    entetes = signer('PUT', hote, chemin, corps, {'content-type': type_mime, 'cache-control': cache},
                     cfg['R2_ACCESS_KEY_ID'], cfg['R2_SECRET_ACCESS_KEY'], datetime.now(timezone.utc))
    entetes.pop('host')
    reponse = (client or httpx.Client(timeout=60)).put(f'https://{hote}{quote(chemin, safe="/-_.~")}', content=corps, headers=entetes)
    if reponse.status_code >= 300:
        raise RuntimeError(f'R2 {reponse.status_code} : {reponse.text[:200]}')
    return url_publique(cle, cfg)


def url_publique(cle, cfg):
    base_url = (cfg.get('R2_URL_PUBLIQUE') or '').rstrip('/')
    return f'{base_url}/{cle}' if base_url else None


def cle_r2(source, erp_id):
    return f'erp/{source}/{int(erp_id)}.webp'


def index(cx, cfg):
    """Le manifeste lu par l'ERP : la dernière image réussie de chaque article suivi."""
    lignes = []
    for a in cx.execute('select * from articles where ignore=0 order by source, erp_id'):
        img = cx.execute("select * from images where source=? and erp_id=? and statut='ok' order by id desc limit 1",
                         (a['source'], a['erp_id'])).fetchone()
        if img:
            lignes.append({'source': a['source'], 'erp_id': a['erp_id'], 'reference': a['reference'], 'nom': a['nom'],
                           'cle': img['cle_r2'], 'url': url_publique(img['cle_r2'], cfg), 'version': img['version'],
                           'a_jour': img['empreinte'] == a['empreinte'], 'genere_le': img['cree_le'], 'octets': img['octets']})
    return {'genere_le': maintenant(), 'images': lignes}


# --- Passage -----------------------------------------------------------------------------------------------------------

@contextmanager
def _exclusif(attendre=False):
    """Une génération à la fois (file de l'ERP, rattrapage, ligne de commande) ; sans `attendre`, rend False si c'est pris."""
    DOSSIER.mkdir(parents=True, exist_ok=True)
    with open(VERROU, 'w') as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | (0 if attendre else fcntl.LOCK_NB))
        except BlockingIOError:
            yield False
            return
        try:
            yield True
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def passage(origine='planifié', cfg=None, lecteur=None, generateur=None, envoyeur=None, base_chemin=None):
    """Un tour complet : lire l'ERP, générer ce qui manque (dans les plafonds), envoyer dans R2, noter l'historique."""
    cfg = config() if cfg is None else cfg
    manque = manquants(cfg, GENERATION)
    lecteur = lecteur or lire_erp
    generateur = generateur or (lambda texte, style: generer_openai(texte, cfg, style))
    envoyeur = envoyeur or (lambda cle, corps, mime: envoyer_r2(cle, corps, mime, cfg))
    with _exclusif() as libre:
        if not libre:
            return {'message': 'Un passage est déjà en cours.'}
        debut = maintenant()
        with base(base_chemin) as cx:
            pid = cx.execute('insert into passages(debut, origine) values(?, ?)', (debut, origine)).lastrowid
            cx.commit()
            resultat = {'articles': 0, 'nouveaux': 0, 'generees': 0, 'erreurs': 0, 'message': ''}
            try:
                articles = lecteur()
                resultat['articles'] = len(articles)
                resultat['nouveaux'] = enregistrer_articles(cx, articles, debut)
                cx.commit()
                faire = a_generer(cx)
                if manque:
                    resultat['message'] = f'{len(faire)} image(s) à faire ; réglages manquants : {", ".join(manque)}.'
                    faire = []
                restant = max(0, _entier(cfg, 'IMAGES_PLAFOND_JOUR', PLAFOND_JOUR) - generees_aujourdhui(cx, debut))
                if len(faire) > min(restant, PAR_PASSAGE):
                    resultat['message'] = (f'{len(faire)} image(s) à faire, {min(restant, PAR_PASSAGE)} dans ce passage '
                                           f'(plafond : {PAR_PASSAGE} par passage, {_entier(cfg, "IMAGES_PLAFOND_JOUR", PLAFOND_JOUR)} par jour).')
                    faire = faire[:min(restant, PAR_PASSAGE)]
                style = references()
                for article in faire:
                    ok = _une_image(cx, article, cfg, style, generateur, envoyeur)
                    resultat['generees' if ok else 'erreurs'] += 1
                if resultat['generees'] and not manque:
                    try:
                        envoyeur('erp/index.json', json.dumps(index(cx, cfg), ensure_ascii=False, indent=1).encode(),
                                 'application/json')
                    except Exception as exc:  # l'image est en place ; le manifeste sera réécrit au prochain passage réussi
                        resultat['message'] = (resultat['message'] + f' Manifeste non envoyé : {str(exc)[:200]}').strip()
            except Exception as exc:
                resultat['message'] = f'Passage interrompu : {str(exc)[:300]}'
            cx.execute('update passages set fin=?, articles=?, nouveaux=?, generees=?, erreurs=?, message=? where id=?',
                       (maintenant(), resultat['articles'], resultat['nouveaux'], resultat['generees'], resultat['erreurs'],
                        resultat['message'] or None, pid))
            return resultat


def _une_image(cx, article, cfg, style, generateur, envoyeur):
    source, erp_id = article['source'], article['erp_id']
    version = 1 + (cx.execute("select count(*) from images where source=? and erp_id=? and statut='ok'", (source, erp_id)).fetchone()[0])
    texte = prompt(article, bool(style))
    ligne = {'source': source, 'erp_id': erp_id, 'version': version, 'empreinte': article['empreinte'], 'prompt': texte,
             'modele': cfg.get('IMAGES_MODELE') or MODELE, 'qualite': cfg.get('IMAGES_QUALITE') or QUALITE, 'taille': TAILLE,
             'references_jointes': len(style), 'cree_le': maintenant()}
    depart = time.monotonic()
    try:
        corps, usage = generateur(texte, style)
        if not corps.startswith(b'RIFF') or corps[8:12] != b'WEBP':
            raise RuntimeError('Le modèle n’a pas rendu une image WebP.')
        FICHIERS.mkdir(parents=True, exist_ok=True)
        fichier = FICHIERS / f'{source}-{erp_id}-v{version}.webp'
        fichier.write_bytes(corps)
        cle = cle_r2(source, erp_id)
        url = envoyeur(cle, corps, 'image/webp')
        ligne.update(statut='ok', octets=len(corps), tokens_entree=usage.get('input_tokens'), tokens_sortie=usage.get('output_tokens'),
                     cout_usd=cout(usage), cle_r2=cle, url=url, fichier=fichier.name)
    except Exception as exc:
        ligne.update(statut='erreur', erreur=str(exc)[:500])
    ligne['duree_s'] = round(time.monotonic() - depart, 1)
    noms = list(ligne)
    cx.execute(f'insert into images({", ".join(noms)}) values({", ".join("?" * len(noms))})', [ligne[n] for n in noms])
    # « Regénérer » vaut pour un essai : après un échec, la fiche retombe dans la règle des ESSAIS échecs au plus.
    cx.execute('update articles set force=0 where source=? and erp_id=?', (source, erp_id))
    cx.commit()
    return ligne['statut'] == 'ok'


def lancer_en_arriere_plan(origine='page'):
    """Bouton « Rattraper » : lit l'ERP une fois et génère ce qui manque, à côté du portail."""
    threading.Thread(target=passage, kwargs={'origine': origine}, daemon=True).start()


# --- Appel de l'ERP (hook) ----------------------------------------------------------------------------------------------

NATURES_BRUTES = {'brut', 'brute', 'raw', 'cru', 'crue'}


def _normaliser(nom):
    import unicodedata
    sans_accents = ''.join(c for c in unicodedata.normalize('NFKD', nom.lower()) if not unicodedata.combining(c))
    return ' '.join(re.sub(r'[^a-z0-9]+', ' ', sans_accents).split())


def identifiant(donnees, nom):
    """L'`id` de l'ERP s'il est donné ; sinon un identifiant tiré du nom : même nom, même image (une seule génération)."""
    brut = donnees.get('id')
    if brut not in (None, ''):
        texte = str(brut).strip()
        if texte.isdigit() and 0 < int(texte) < 2 ** 63:
            return int(texte)
        raise ValueError('Champ « id » : un identifiant entier positif est attendu (ou aucun id : le nom suffit).')
    return int(hashlib.sha256(_normaliser(nom).encode()).hexdigest()[:15], 16)


def article_du_hook(donnees):
    """L'article décrit par l'appel de l'ERP ; ValueError avec une raison lisible par Clément.

    Accepte le corps de création d'un article de l'ERP tel quel (`name`, `nature`, `category`, `family`, `supplierRef`…) :
    sans `type`, c'est un ingrédient ; sans `id`, le nom identifie l'image ; les champs inutiles à l'image sont ignorés."""
    if not isinstance(donnees, dict):
        raise ValueError('Corps JSON attendu : un objet.')
    type_brut = str(donnees.get('type') or donnees.get('source') or 'ingredient').strip().lower()
    source = ALIAS.get(type_brut)
    if not source:
        raise ValueError('Champ « type » : « ingredient » (par défaut) ou « produit ».')
    nom = str(donnees.get('nom') or donnees.get('name') or '').strip()
    if not nom or len(nom) > 200:
        raise ValueError('Champ « name » attendu (200 caractères au plus).')
    erp_id = identifiant(donnees, nom)
    texte = lambda *cles: next((str(donnees[c]).strip()[:400] for c in cles if donnees.get(c) not in (None, '')), None)
    fournisseur = donnees.get('supplierRef') if isinstance(donnees.get('supplierRef'), dict) else {}
    reference = texte('reference', 'sku') or (str(fournisseur.get('code')).strip()[:100] if fournisseur.get('code') else None)
    details = texte('details', 'description', 'notes')
    nature = str(donnees.get('nature') or '').strip().lower()
    if nature and nature not in NATURES_BRUTES:
        details = f'prepared, processed product ({nature})' + (f'; {details}' if details else '')
    return {'source': source, 'erp_id': erp_id, 'nom': nom, 'reference': reference,
            'categorie': texte('categorie', 'category'), 'sous_categorie': texte('sous_categorie', 'subcategory', 'family'),
            'details': details}


def _noter_appel(cx, article, statut, message=None):
    cx.execute('insert into appels(recu_le, source, erp_id, nom, statut, message) values(?,?,?,?,?,?)',
               (maintenant(), article.get('source'), article.get('erp_id'), article.get('nom'), statut, message))


def recevoir(donnees, cfg=None, base_chemin=None, demarrer=True):
    """Appel de l'ERP : enregistre l'article, met sa génération en file et rend tout de suite l'adresse de l'image."""
    cfg = config() if cfg is None else cfg
    article = article_du_hook(donnees)
    cle = cle_r2(article['source'], article['erp_id'])
    reponse = {'type': article['source'], 'id': article['erp_id'], 'cle': cle, 'url': url_publique(cle, cfg)}
    with base(base_chemin) as cx:
        quand = maintenant()
        enregistrer_articles(cx, [article], quand)
        if donnees.get('regenerer'):
            cx.execute('update articles set force=1, ignore=0 where source=? and erp_id=?', (article['source'], article['erp_id']))
        ligne = cx.execute('select ignore from articles where source=? and erp_id=?', (article['source'], article['erp_id'])).fetchone()
        a_faire = any(a['source'] == article['source'] and a['erp_id'] == article['erp_id'] for a in a_generer(cx))
        manque = manquants(cfg, GENERATION)
        if ligne['ignore']:
            statut, message = 'ignore', 'Article ignoré depuis l’Atelier : aucune image.'
        elif not a_faire and cx.execute("select 1 from images where source=? and erp_id=? and statut='ok'",
                                        (article['source'], article['erp_id'])).fetchone():
            statut, message = 'a_jour', 'L’image existe déjà pour cette fiche.'
        elif not a_faire:
            statut, message = 'bloque', f'{ESSAIS} échecs pour cette fiche : à relancer depuis l’Atelier (« Regénérer »).'
        elif manque:
            statut, message = 'non_configure', f'Génération pas encore configurée dans l’Atelier ({", ".join(manque)}).'
        elif generees_aujourdhui(cx, quand) >= _entier(cfg, 'IMAGES_PLAFOND_JOUR', PLAFOND_JOUR):
            statut, message = 'plafond', 'Plafond d’images du jour atteint : l’article sera fait par un rattrapage.'
        else:
            statut, message = 'en_cours', 'Image en cours de génération (environ une minute).'
        _noter_appel(cx, article, statut, None if statut == 'en_cours' else message)
    if statut == 'en_cours' and demarrer:
        _FILE.put((article['source'], article['erp_id']))
        _demarrer_ouvrier()
    return dict(reponse, statut=statut, message=message)


_FILE = queue.Queue()
_OUVRIER = {'fil': None}
_OUVRIER_VERROU = threading.Lock()


def _demarrer_ouvrier():
    with _OUVRIER_VERROU:
        if _OUVRIER['fil'] is None or not _OUVRIER['fil'].is_alive():
            _OUVRIER['fil'] = threading.Thread(target=_ouvrier, daemon=True, name='images-erp')
            _OUVRIER['fil'].start()


def _ouvrier():
    while True:
        source, erp_id = _FILE.get()
        try:
            traiter(source, erp_id)
        except Exception:
            pass  # l'échec est noté dans l'historique par _une_image ; la file continue
        finally:
            _FILE.task_done()


def en_file():
    return _FILE.qsize()


def traiter(source, erp_id, cfg=None, generateur=None, envoyeur=None, base_chemin=None):
    """Génère l'image d'un article s'il en a besoin ; rend True, False (échec) ou None (rien à faire)."""
    cfg = config() if cfg is None else cfg
    if manquants(cfg, GENERATION):
        return None
    generateur = generateur or (lambda texte, style: generer_openai(texte, cfg, style))
    envoyeur = envoyeur or (lambda cle, corps, mime: envoyer_r2(cle, corps, mime, cfg))
    with _exclusif(attendre=True), base(base_chemin) as cx:
        article = next((a for a in a_generer(cx) if a['source'] == source and a['erp_id'] == int(erp_id)), None)
        if article is None or generees_aujourdhui(cx, maintenant()) >= _entier(cfg, 'IMAGES_PLAFOND_JOUR', PLAFOND_JOUR):
            return None
        ok = _une_image(cx, article, cfg, references(), generateur, envoyeur)
        if ok:
            try:
                envoyeur('erp/index.json', json.dumps(index(cx, cfg), ensure_ascii=False, indent=1).encode(), 'application/json')
            except Exception:
                pass  # l'image est en place ; le manifeste sera réécrit à la prochaine image
        return ok


# --- Actions de la page -------------------------------------------------------------------------------------------------

def _article(cx, source, erp_id):
    if source not in SOURCES:
        raise ValueError('Source inconnue.')
    a = cx.execute('select * from articles where source=? and erp_id=?', (source, int(erp_id))).fetchone()
    if a is None:
        raise ValueError('Article inconnu.')
    return a


def regenerer(source, erp_id, base_chemin=None):
    with base(base_chemin) as cx:
        _article(cx, source, erp_id)
        cx.execute('update articles set force=1, ignore=0 where source=? and erp_id=?', (source, int(erp_id)))


def ignorer(source, erp_id, oui=True, base_chemin=None):
    with base(base_chemin) as cx:
        _article(cx, source, erp_id)
        cx.execute('update articles set ignore=?, force=0 where source=? and erp_id=?', (1 if oui else 0, source, int(erp_id)))


def fichier(image_id, base_chemin=None):
    with base(base_chemin) as cx:
        img = cx.execute("select fichier from images where id=? and statut='ok'", (int(image_id),)).fetchone()
    if not img or not img['fichier']:
        raise ValueError('Image inconnue.')
    chemin = (FICHIERS / img['fichier']).resolve()
    if chemin.parent != FICHIERS.resolve() or not chemin.is_file():
        raise ValueError('Image absente.')
    return chemin


# --- Tableau de bord ----------------------------------------------------------------------------------------------------

def vue(base_chemin=None, cfg=None):
    cfg = config() if cfg is None else cfg
    with base(base_chemin) as cx:
        articles = []
        for a in cx.execute('select * from articles order by ignore, source, erp_id'):
            imgs = [dict(i) for i in cx.execute('select * from images where source=? and erp_id=? order by id desc', (a['source'], a['erp_id']))]
            derniere_ok = next((i for i in imgs if i['statut'] == 'ok'), None)
            echecs = 0
            for i in imgs:
                if i['statut'] != 'erreur' or i['empreinte'] != a['empreinte']:
                    break
                echecs += 1
            if a['ignore']:
                etat = 'ignore'
            elif a['force']:
                etat = 'a_faire'
            elif derniere_ok and derniere_ok['empreinte'] == a['empreinte']:
                etat = 'ok'
            elif echecs >= ESSAIS:
                etat = 'bloque'
            elif echecs:
                etat = 'erreur'
            else:
                etat = 'a_faire' if not derniere_ok else 'a_refaire'
            articles.append(dict(a, etat=etat, source_nom=NOMS_SOURCES.get(a['source'], a['source']), image=derniere_ok,
                                 derniere=imgs[0] if imgs else None, nb_versions=sum(1 for i in imgs if i['statut'] == 'ok'),
                                 cout_total=round(sum(i['cout_usd'] or 0 for i in imgs), 4)))
        historique = [dict(i) for i in cx.execute(
            'select images.*, articles.nom from images left join articles using(source, erp_id) order by images.id desc limit 60')]
        passages = [dict(p) for p in cx.execute('select * from passages order by id desc limit 12')]
        appels = [dict(p) for p in cx.execute('select * from appels order by id desc limit 30')]
        mois = maintenant()[:7]
        totaux = cx.execute("select count(*) n, coalesce(sum(cout_usd), 0) c from images where statut='ok'").fetchone()
        du_mois = cx.execute("select count(*) n, coalesce(sum(cout_usd), 0) c from images where substr(cree_le, 1, 7)=?", (mois,)).fetchone()
        aujourdhui = generees_aujourdhui(cx, maintenant())
    compte = {e: sum(1 for a in articles if a['etat'] == e) for e in ('ok', 'a_faire', 'a_refaire', 'erreur', 'bloque', 'ignore')}
    return {
        'articles': articles, 'historique': historique, 'passages': passages, 'appels': appels, 'en_file': en_file(), 'compte': compte,
        'total_images': totaux['n'], 'cout_total': round(totaux['c'], 2), 'images_mois': du_mois['n'], 'cout_mois': round(du_mois['c'], 2),
        'aujourdhui': aujourdhui, 'plafond_jour': _entier(cfg, 'IMAGES_PLAFOND_JOUR', PLAFOND_JOUR), 'par_passage': PAR_PASSAGE,
        'manquants': manquants(cfg), 'modele': cfg.get('IMAGES_MODELE') or MODELE, 'qualite': cfg.get('IMAGES_QUALITE') or QUALITE,
        'references': [p.name for p in references()], 'url_publique': bool(cfg.get('R2_URL_PUBLIQUE')),
        'bucket': cfg.get('R2_BUCKET'), 'sources': NOMS_SOURCES,
    }


if __name__ == '__main__':
    print(json.dumps(passage(origine='commande'), ensure_ascii=False))
