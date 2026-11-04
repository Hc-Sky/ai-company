"""Aperçu d'articles et de pages web : l'agent fournit l'article en données, l'Atelier montre le résultat Google,
les contrôles SEO (sans modèle) et la page dans une mise en page provisoire, en attendant le gabarit du vrai site.
Rien n'est publié.
"""
from html import escape
import json
from pathlib import Path
import re
from urllib.parse import urlparse

from markupsafe import Markup

from coordination import tableau

MAX_ARTICLES = 4
SLUG = re.compile(r'[a-z0-9]+(?:-[a-z0-9]+)*')
GENRES = {'article', 'page'}
# Repères de longueur affichée par Google (en caractères, approximation des pixels) : au-delà, le texte est souvent coupé.
TITRE_MIN, TITRE_MAX = 30, 60
DESCRIPTION_MIN, DESCRIPTION_MAX = 120, 158


class ArticleRefuse(ValueError):
    pass


def _texte(valeur, maximum, nom, requis=False):
    if valeur is None and not requis:
        return ''
    if not isinstance(valeur, str) or (requis and not valeur.strip()):
        raise ArticleRefuse(nom + ' manquant ou invalide')
    valeur = ' '.join(''.join(c if c >= ' ' else ' ' for c in valeur).split())
    if len(valeur) > maximum:
        raise ArticleRefuse(f'{nom} trop long ({len(valeur)} caractères, {maximum} au plus)')
    return valeur


def _corps(valeur):
    if not isinstance(valeur, str) or not valeur.strip():
        raise ArticleRefuse('corps manquant')
    if len(valeur) > 20000:
        raise ArticleRefuse('corps trop long (20 000 caractères au plus)')
    return ''.join(c if c >= ' ' or c in '\n\t' else ' ' for c in valeur).strip()


def valider(donnees):
    """Rend les articles normalisés. Les longueurs SEO ne bloquent pas : elles deviennent des contrôles visibles."""
    if not isinstance(donnees, dict) or not isinstance(donnees.get('articles'), list) or not 1 <= len(donnees['articles']) <= MAX_ARTICLES:
        raise ArticleRefuse(f'1 à {MAX_ARTICLES} articles attendus')
    sortie, slugs = [], set()
    for rang, a in enumerate(donnees['articles'], 1):
        if not isinstance(a, dict):
            raise ArticleRefuse(f'article {rang} illisible')
        slug = str(a.get('slug') or '').strip('/')
        if not SLUG.fullmatch(slug) or len(slug) > 80 or slug in slugs:
            raise ArticleRefuse(f'article {rang} : slug en minuscules et tirets, unique (reçu « {slug[:40]} »)')
        slugs.add(slug)
        liens = a.get('liens_internes') or []
        if not isinstance(liens, list) or len(liens) > 20 or any(not isinstance(l, dict) for l in liens):
            raise ArticleRefuse(f'article {rang} : liens_internes invalides')
        sources = a.get('sources') or []
        if not isinstance(sources, list) or len(sources) > 8 or any(not isinstance(x, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,63}', x) for x in sources):
            raise ArticleRefuse(f'article {rang} : sources invalides')
        image = a.get('image') or {}
        action = a.get('appel_action') or {}
        if not isinstance(image, dict) or not isinstance(action, dict):
            raise ArticleRefuse(f'article {rang} : image ou appel_action invalide')
        sortie.append({
            'genre': a.get('genre') if a.get('genre') in GENRES else 'article',
            'titre_seo': _texte(a.get('titre_seo'), 120, f'article {rang} : titre_seo', True),
            'description': _texte(a.get('description'), 320, f'article {rang} : description', True),
            'slug': slug,
            'h1': _texte(a.get('h1'), 140, f'article {rang} : h1', True),
            'requete_cible': _texte(a.get('requete_cible'), 80, 'requete_cible'),
            'silo': _texte(a.get('silo'), 60, 'silo'),
            'page_mere': _texte(a.get('page_mere'), 120, 'page_mere'),
            'chapeau': _texte(a.get('chapeau'), 600, 'chapeau'),
            'corps': _corps(a.get('corps')),
            'liens_internes': [{'ancre': _texte(l.get('ancre'), 80, 'ancre', True), 'vers': _texte(l.get('vers'), 160, 'vers', True)} for l in liens],
            'image': {'description': _texte(image.get('description'), 200, 'description d’image'), 'alt': _texte(image.get('alt'), 160, 'texte alternatif')},
            'appel_action': {'texte': _texte(action.get('texte'), 80, 'appel à l’action'), 'vers': _texte(action.get('vers'), 160, 'lien de l’appel à l’action')},
            'sources': list(dict.fromkeys(sources)),
        })
    return {'articles': sortie}


def domaine(dossier):
    """Le domaine du site de l'activité, lu dans sa source « site » ; sinon un nom d'attente."""
    try:
        documents = json.loads((Path(dossier) / 'sources-manifest.json').read_text())['documents']
    except (OSError, ValueError, KeyError):
        documents = []
    for d in documents:
        if str(d.get('doc_id', '')).upper().endswith('-SITE') and d.get('url'):
            hote = urlparse(d.get('final_url') or d['url']).hostname or ''
            if hote:
                return hote.removeprefix('www.')
    return 'site-a-venir.fr'


def _mots(texte):
    return re.findall(r"[0-9A-Za-zÀ-ÖØ-öø-ÿœŒ’'-]+", texte)


def _contient(texte, requete):
    norme = lambda t: ' '.join(re.sub(r'[^0-9a-zà-öø-ÿœ]+', ' ', t.lower()).split())
    return bool(requete) and norme(requete) in norme(texte)


def controles(a):
    """Contrôles SEO déterministes : état ok, attention ou non, avec un libellé. Ils informent, ils ne publient ni ne bloquent."""
    sortie = []
    def ajouter(libelle, etat, detail):
        sortie.append({'libelle': libelle, 'etat': etat, 'detail': detail})
    n = len(a['titre_seo'])
    ajouter('Title', 'ok' if TITRE_MIN <= n <= TITRE_MAX else 'attention', f'{n} caractères (idéal {TITRE_MIN} à {TITRE_MAX})' + (' : risque d’être coupé dans Google' if n > TITRE_MAX else ''))
    n = len(a['description'])
    ajouter('Méta-description', 'ok' if DESCRIPTION_MIN <= n <= DESCRIPTION_MAX else 'attention', f'{n} caractères (idéal {DESCRIPTION_MIN} à {DESCRIPTION_MAX})')
    titres = re.findall(r'^\s*(#{1,6})\s', a['corps'], re.M)
    ajouter('Un seul H1', 'non' if '#' in titres else 'ok', 'le corps contient un titre de niveau 1 en plus du H1' if '#' in titres else 'le H1 est le titre de la page')
    intertitres = sum(t == '##' for t in titres)
    ajouter('Intertitres', 'ok' if intertitres >= 2 else 'attention', f'{intertitres} intertitre(s) H2')
    mots = len(_mots(a['chapeau'] + ' ' + a['corps']))
    minimum = 600 if a['genre'] == 'article' else 300
    ajouter('Longueur', 'ok' if mots >= minimum else 'attention', f'{mots} mots (repère : {minimum} au moins pour une {"article" if a["genre"] == "article" else "page"} utile)'.replace('une article', 'un article'))
    if a['requete_cible']:
        premier = (a['chapeau'] or a['corps'])[:400]
        manque = [nom for nom, texte in [('title', a['titre_seo']), ('H1', a['h1']), ('introduction', premier)] if not _contient(texte, a['requete_cible'])]
        ajouter('Requête cible', 'ok' if not manque else 'attention', f'« {a["requete_cible"]} »' + (' absente : ' + ', '.join(manque) if manque else ' dans le title, le H1 et l’introduction'))
    else:
        ajouter('Requête cible', 'attention', 'non précisée')
    liens = a['liens_internes']
    vers_mere = bool(a['page_mere']) and any(a['page_mere'].strip('/') in l['vers'] or l['vers'].strip('/') in a['page_mere'] for l in liens)
    ajouter('Maillage interne', 'ok' if len(liens) >= 2 and (vers_mere or not a['page_mere']) else 'attention',
            f'{len(liens)} lien(s)' + ('' if not a['page_mere'] else (', dont la page mère' if vers_mere else ', sans lien vers la page mère')))
    ajouter('Image', 'ok' if a['image']['alt'] else 'attention', 'texte alternatif prévu' if a['image']['alt'] else 'texte alternatif manquant')
    ajouter('URL', 'ok' if len(a['slug']) <= 60 and a['slug'].count('-') <= 8 else 'attention', '/' + a['slug'] + '/')
    return sortie


def _coupe(texte, n):
    return texte if len(texte) <= n else texte[:n].rsplit(' ', 1)[0].rstrip(' ,;:') + ' …'


def resultat_google(a, site):
    """L'extrait tel qu'il apparaîtra dans une page de résultats, coupé comme Google le ferait à peu près."""
    return Markup(f'<div class="serp"><div class="serp-site"><span class="serp-icone" aria-hidden="true">{escape(site[:1].upper())}</span><span><span class="serp-nom">{escape(site)}</span>'
                  f'<span class="serp-url">https://{escape(site)} › {escape(a["slug"])}</span></span></div>'
                  f'<p class="serp-titre">{escape(_coupe(a["titre_seo"], TITRE_MAX))}</p><p class="serp-description">{escape(_coupe(a["description"], DESCRIPTION_MAX))}</p></div>')


def page(a, site, marque):
    """Mise en page provisoire du site : fil d'Ariane, H1, chapeau, image, corps, liens, appel à l'action."""
    fil = ' › '.join(escape(x) for x in [marque, a['silo'] or None, a['h1']] if x)
    corps = str(tableau.markdown(a['corps']))
    image = (f'<div class="site-image" role="img" aria-label="{escape(a["image"]["alt"])}"><span>Image : {escape(a["image"]["description"] or a["image"]["alt"])}</span></div>'
             if a['image']['description'] or a['image']['alt'] else '')
    liens = ''.join(f'<li><span class="site-lien">{escape(l["ancre"])}</span> <span class="site-vers">→ {escape(l["vers"])}</span></li>' for l in a['liens_internes'])
    action = (f'<p class="site-action"><span>{escape(a["appel_action"]["texte"])}</span></p>' if a['appel_action']['texte'] else '')
    return Markup(f'<div class="site-apercu"><div class="site-entete"><span class="site-marque">{escape(marque)}</span><span class="site-domaine">{escape(site)}/{escape(a["slug"])}/</span></div>'
                  f'<article class="site-page"><p class="site-fil">{fil}</p><h1 class="site-h1">{escape(a["h1"])}</h1>'
                  + (f'<p class="site-chapeau">{escape(a["chapeau"])}</p>' if a['chapeau'] else '') + image + f'<div class="site-corps">{corps}</div>' + action
                  + (f'<aside class="site-liens"><p>Liens internes prévus</p><ul>{liens}</ul></aside>' if liens else '') + '</article></div>')


def releve(donnees):
    """Pour le contrôle qualité : métadonnées, contrôles et texte de chaque article."""
    sortie = []
    for a in donnees['articles']:
        etats = ' ; '.join(f"{c['libelle']} {c['etat']} ({c['detail']})" for c in controles(a))
        sortie.append(f"« {a['h1']} » ({a['genre']}, /{a['slug']}/, sources {','.join(a['sources']) or 'aucune'}) — title : {a['titre_seo']} — description : {a['description']} — contrôles : {etats}\n"
                      f"Chapeau : {a['chapeau']}\nCorps : {a['corps'][:5000]}\nLiens : " + ' ; '.join(f"{l['ancre']} → {l['vers']}" for l in a['liens_internes']))
    return '\n'.join(sortie)
