"""Rendus de mission choisis au cadrage. L'agent fournit des données, l'Atelier les dessine : aucun code d'agent n'est affiché.

Carte interactive (arborescence, cocon sémantique, parcours, organisation) et graphiques (chiffres clés, barres, nuage, courbe, camembert, tableau).
"""
from hashlib import sha256
import json
from pathlib import Path
import re

from coordination import rendu_article as ra,rendu_graphiques as rg

CATALOGUE={'carte':'carte interactive','graphiques':'graphiques','article':'aperçu d’article ou de page'}
FICHIER={'carte':'carte.json','graphiques':'graphiques.json','article':'articles.json'}
MAX_NOEUDS=80
MAX_LIENS=150
MAX_GROUPES=12
GENRES={'accueil','mere','fille','article','page','etape','element'}
STATUTS={'existant','propose','conditionnel'}
IDENT=re.compile(r'[a-z0-9][a-z0-9-]{0,39}')
SOURCE=re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{0,63}')
CONTROLE=re.compile(r'[\x00-\x08\x0b-\x1f\x7f]')

CADRAGE='''
## Rendus possibles
Champ rendus du cadrage : liste des rendus utiles au lecteur, [] si le texte suffit. Choisir selon la mission, jamais par habitude.
- "carte" : carte interactive dessinée par l’Atelier (zoom, déplacement, survol) pour une structure : architecture de site, cocon sémantique, arborescence, parcours, organisation.
- "graphiques" : chiffres clés, barres, nuage de points, courbe, camembert ou tableau, dessinés par l’Atelier, seulement si la mission compare ou suit des chiffres présents dans les sources. Jamais pour des chiffres à inventer.
- "article" : quand la mission rédige un article de blog ou une page de site ; l’Atelier montre le résultat Google, les contrôles SEO et la page telle qu’elle s’affichera.
Le champ visuels reste réservé aux images courtes qui se lisent en quelques secondes (post, comparatif simple, Studio visuel). Une architecture, un cocon ou un plan prend une carte, pas une image.
'''
CONSIGNE='''
## Carte à produire
En plus du livrable, rendre la carte dans un bloc <carte.json> de la réponse finale. L’Atelier la dessine : ne rien dessiner, aucun HTML. Le livrable reste complet ; la carte en montre la structure. Si le refus ou les défauts concernent la carte, la rendre corrigée dans son bloc <carte.json>, même si une consigne plus bas ne cite que le livrable.
Format : {"titre":"…","groupes":[{"id":"…","nom":"…"}],"noeuds":[{"id":"…","titre":"…","parent":"…","groupe":"…","genre":"…","statut":"…","url":"/…","detail":"…","sources":["DOC-ID"]}],"liens":[{"de":"…","vers":"…","ancre":"…"}]}
- id : minuscules, chiffres et tirets. 80 nœuds et 150 liens au plus.
- parent dessine la hiérarchie (absent pour la racine). liens : liens transversaux seulement (maillage interne), sans répéter les liens parent-enfant ; ancre = texte du lien proposé.
- groupe : silo ou famille, 6 au plus pour rester lisible. genre : accueil, mere, fille, article, page, etape ou element. statut : existant (observé dans les sources), propose ou conditionnel (dépend d’une information manquante).
- titre court (80 caractères), detail en une ou deux phrases, url facultative (chemin proposé), sources par doc_id. Mêmes faits que le livrable, rien d’inventé.
PLACEMENT'''
CONSIGNE_GRAPHIQUES='''
## Graphiques à produire
En plus du livrable, rendre les graphiques dans un bloc <graphiques.json> de la réponse finale. L’Atelier les dessine : ne rien dessiner, aucun HTML. Chaque chiffre vient d’une source citée ; une valeur inconnue vaut null et s’affiche « inconnu », jamais 0 ni une estimation présentée comme un fait. Si le refus ou les défauts concernent un graphique, le rendre corrigé dans ce bloc.
Format : {"graphiques":[{"titre":"…","type":"…","unite":"€","categories":["…"],"series":[{"nom":"…","valeurs":[12,null]}],"sources":["DOC-ID"],"note":"…"}]}
- 4 graphiques au plus, chacun pour une question précise ; le titre dit ce que le lecteur doit voir. Choisir la forme selon la question, et varier : deux graphiques ne répètent pas la même forme pour la même information.
- chiffres : 1 à 6 nombres à retenir (prix d’entrée, écart, total), une série ; "unites" (une par chiffre) et "details" (un texte court par chiffre) facultatifs. Préférer des chiffres clés à des barres toutes égales.
- barres : comparer des quantités entre catégories (16 au plus, 6 séries au plus).
- nuage : la relation entre deux mesures (par exemple prix et nombre de personnes) ; exactement deux séries, l’axe horizontal puis l’axe vertical, une catégorie par point ; "unites" : [unité horizontale, unité verticale].
- courbe : une évolution dans le temps, catégories dans l’ordre (36 au plus).
- camembert : les parts d’un tout, une seule série positive, 6 parts au plus (le reste est regroupé en « Autres »).
- tableau : quand les valeurs exactes comptent plus que leur forme.
- une valeur par catégorie dans chaque série ; unite facultative (€, %, h, kg…) pour tout le graphique, ou par série quand les colonnes diffèrent ("series":[{"nom":"Prix","unite":"€",…},{"nom":"Personnes",…}]) ; note facultative pour une réserve courte.
PLACEMENT'''


CONSIGNE_ARTICLE='''
## Articles à produire
Rendre chaque article ou page, prêt pour le site, dans un bloc <articles.json> de la réponse finale ; l’Atelier en montre le résultat Google, les contrôles SEO et la page. Rien n’est publié. Si le refus ou les défauts concernent un article, le rendre corrigé dans ce bloc.
Format : {"articles":[{"genre":"article|page","titre_seo":"…","description":"…","slug":"…","h1":"…","requete_cible":"…","silo":"…","page_mere":"/…/","chapeau":"…","corps":"## Intertitre\n…","liens_internes":[{"ancre":"…","vers":"/…/"}],"image":{"description":"…","alt":"…"},"appel_action":{"texte":"…","vers":"/…/"},"sources":["DOC-ID"]}]}
- 4 articles au plus. titre_seo de 30 à 60 caractères, description de 120 à 158, slug en minuscules et tirets ; le H1 peut différer du title.
- corps en Markdown sans titre de niveau 1 : des intertitres ##, des paragraphes courts, des listes si utiles ; 600 mots environ pour un article, 300 pour une page. Écrit pour le lecteur du site, sans citation interne ni doc_id : les sources vont dans "sources".
- requete_cible : l’expression visée, présente dans le title, le H1 et l’introduction, sans répétition forcée. Aucun volume de recherche inventé.
- liens_internes : 2 au moins, dont la page mère quand elle existe ; image : description du visuel souhaité et texte alternatif, sans inventer de photo réelle.
- Le livrable reste le document de travail (choix, sources, limites) ; il place chaque aperçu avec [[article-1]] à [[article-4]].
'''
PLACEMENT='''Le livrable est un document que les rendus illustrent : un titre (#), une synthèse de 3 à 5 lignes, puis une partie (##) par question, chacune avec son rendu, enfin les limites et la suite. Placer chaque rendu dans livrable.md à l’endroit où il sert, seul sur sa ligne : [[graphique-1]] à [[graphique-4]] dans l’ordre du bloc <graphiques.json>, [[carte]], [[visuel-1]]. Une phrase avant dit ce qu’il montre, une à trois après l’interprètent ; ne pas recopier ses chiffres en liste.
'''
CONSIGNE=CONSIGNE.replace('PLACEMENT',PLACEMENT);CONSIGNE_GRAPHIQUES=CONSIGNE_GRAPHIQUES.replace('PLACEMENT','')


class RenduRefuse(ValueError):
    pass


def valider_cadrage(valeur):
    if not isinstance(valeur,list) or len(valeur)>len(CATALOGUE) or len(set(map(str,valeur)))!=len(valeur) or any(v not in CATALOGUE for v in valeur):raise ValueError('Rendus du cadrage invalides')
    return valeur


def prevus(cadrage):
    valeur=(cadrage or {}).get('rendus') or []
    return [v for v in valeur if v in CATALOGUE] if isinstance(valeur,list) else []


def fichiers(cadrage):
    return {FICHIER[r] for r in prevus(cadrage)}


def consignes(role,cadrage=None):
    if role=='CMO':return CADRAGE
    if role not in {'WRITER','RESEARCH'}:return ''
    choisis=prevus(cadrage)
    texte=(CONSIGNE.replace(PLACEMENT,'') if 'carte' in choisis else '')+(CONSIGNE_GRAPHIQUES if 'graphiques' in choisis else '')+(CONSIGNE_ARTICLE if 'article' in choisis else '')
    return texte+PLACEMENT if texte else ''


def _texte(valeur,maximum,nom,requis=False):
    if valeur is None and not requis:return ''
    if not isinstance(valeur,str) or (requis and not valeur.strip()):raise RenduRefuse(nom+' manquant ou invalide')
    valeur=' '.join(CONTROLE.sub(' ',valeur).split())
    if len(valeur)>maximum:valeur=valeur[:maximum-1].rstrip()+'…'
    return valeur


def valider_carte(donnees):
    """Rend une carte normalisée : seuls les champs connus, des textes bornés, des références qui existent, sans cycle."""
    if not isinstance(donnees,dict):raise RenduRefuse('carte illisible')
    groupes=[];ids_groupes=set()
    for g in donnees.get('groupes') or []:
        if not isinstance(g,dict) or not IDENT.fullmatch(str(g.get('id',''))) or g['id'] in ids_groupes:raise RenduRefuse('groupe invalide')
        ids_groupes.add(g['id']);groupes.append({'id':g['id'],'nom':_texte(g.get('nom'),60,'nom de groupe',True)})
    if len(groupes)>MAX_GROUPES:raise RenduRefuse(f'{MAX_GROUPES} groupes au plus')
    brut=donnees.get('noeuds')
    if not isinstance(brut,list) or not 1<=len(brut)<=MAX_NOEUDS:raise RenduRefuse(f'1 à {MAX_NOEUDS} nœuds attendus')
    noeuds=[];ids=set()
    for n in brut:
        if not isinstance(n,dict) or not IDENT.fullmatch(str(n.get('id',''))) or n['id'] in ids:raise RenduRefuse('identifiant de nœud invalide ou en double : '+str((n or {}).get('id','?') if isinstance(n,dict) else '?')[:40])
        ids.add(n['id'])
        sources=n.get('sources') or []
        if not isinstance(sources,list) or len(sources)>6 or any(not isinstance(s,str) or not SOURCE.fullmatch(s) for s in sources):raise RenduRefuse('sources invalides pour '+n['id'])
        noeuds.append({'id':n['id'],'titre':_texte(n.get('titre'),80,'titre de '+n['id'],True),'parent':n.get('parent') or None,
                       'groupe':n.get('groupe') if n.get('groupe') in ids_groupes else None,
                       'genre':n.get('genre') if n.get('genre') in GENRES else 'element','statut':n.get('statut') if n.get('statut') in STATUTS else 'propose',
                       'url':_texte(n.get('url'),120,'url'),'detail':_texte(n.get('detail'),300,'detail'),'sources':list(dict.fromkeys(sources))})
    parents={}
    for n in noeuds:
        if n['parent'] is not None and (n['parent'] not in ids or n['parent']==n['id']):raise RenduRefuse('parent inconnu pour '+n['id'])
        parents[n['id']]=n['parent']
    for depart in parents:
        vus=set();courant=depart
        while courant is not None:
            if courant in vus:raise RenduRefuse('hiérarchie circulaire autour de '+depart)
            vus.add(courant);courant=parents[courant]
    liens=[];deja=set()
    brut=donnees.get('liens') or []
    if not isinstance(brut,list) or len(brut)>MAX_LIENS:raise RenduRefuse(f'{MAX_LIENS} liens au plus')
    for l in brut:
        if not isinstance(l,dict) or l.get('de') not in ids or l.get('vers') not in ids or l['de']==l['vers']:raise RenduRefuse('lien vers un nœud inconnu')
        cle=(l['de'],l['vers'])
        # Un lien parent-enfant est déjà dessiné par la hiérarchie.
        if cle in deja or parents[l['vers']]==l['de'] or parents[l['de']]==l['vers']:continue
        deja.add(cle);liens.append({'de':l['de'],'vers':l['vers'],'ancre':_texte(l.get('ancre'),80,'ancre')})
    return {'titre':_texte(donnees.get('titre'),120,'titre') or 'Carte','groupes':groupes,'noeuds':noeuds,'liens':liens}


def fabriquer(job,dossier,cadrage):
    """Valide les rendus prévus après la production. Une erreur ne coupe pas la mission : elle va au contrôle et à l'humain."""
    attendus=prevus(cadrage)
    if not attendus:job.pop('rendus',None);return
    sortie=Path(dossier)/'execution';faits=[];erreurs=[]
    for rendu in attendus:
        chemin=sortie/FICHIER[rendu]
        try:
            if chemin.is_symlink() or not chemin.is_file():raise RenduRefuse('absente de la réponse')
            brut=json.loads(chemin.read_text())
            propre=valider_carte(brut) if rendu=='carte' else rg.valider(brut) if rendu=='graphiques' else ra.valider(brut)
            chemin.write_text(json.dumps(propre,ensure_ascii=False,indent=1)+'\n');chemin.chmod(0o600)
            fait={'type':rendu,'nom':chemin.name,'sha256':sha256(chemin.read_bytes()).hexdigest()}
            fait.update({'noeuds':len(propre['noeuds']),'liens':len(propre['liens'])} if rendu=='carte' else {'graphiques':len(propre['graphiques'])} if rendu=='graphiques' else {'articles':len(propre['articles'])})
            faits.append(fait)
        except (RenduRefuse,rg.GraphiqueRefuse,ra.ArticleRefuse,OSError,UnicodeError,ValueError) as exc:
            erreurs.append({'type':rendu,'nom':chemin.name,'erreur':str(exc) if isinstance(exc,(RenduRefuse,rg.GraphiqueRefuse,ra.ArticleRefuse)) else 'JSON illisible'})
    job['rendus']={'prevus':attendus,'faits':faits,'erreurs':erreurs}


def _lire(job,dossier,fait):
    chemin=Path(dossier)/'execution'/fait['nom']
    try:
        if chemin.is_symlink() or sha256(chemin.read_bytes()).hexdigest()!=fait['sha256']:return None
        return json.loads(chemin.read_text())
    except (OSError,ValueError):return None


def articles(job,dossier,marque=''):
    """Les articles validés : résultat Google, contrôles SEO et page provisoire, prêts à afficher."""
    sortie=[];site=ra.domaine(dossier)
    for fait in (job.get('rendus') or {}).get('faits',[]):
        if fait['type']!='article':continue
        for a in (_lire(job,dossier,fait) or {}).get('articles',[]):
            sortie.append({'h1':a['h1'],'genre':a['genre'],'slug':a['slug'],'site':site,'requete':a['requete_cible'],'serp':ra.resultat_google(a,site),'controles':ra.controles(a),'page':ra.page(a,site,marque or site),'sources':a['sources']})
    return sortie


def lignes(carte):
    """Vue en liste de la carte, dans l'ordre de la hiérarchie : la même information sans le dessin."""
    enfants={};noms={g['id']:g['nom'] for g in carte['groupes']}
    for n in carte['noeuds']:enfants.setdefault(n['parent'],[]).append(n)
    sortie=[]
    def parcourir(parent,niveau):
        for n in enfants.get(parent,[]):
            sortie.append({**n,'niveau':niveau,'groupe_nom':noms.get(n['groupe'],'')});parcourir(n['id'],niveau+1)
    parcourir(None,0)
    return sortie


def affichables(job,dossier):
    """Les cartes dont l'empreinte correspond à ce qui a été validé ; le reste n'est jamais montré."""
    sortie=[]
    for fait in (job.get('rendus') or {}).get('faits',[]):
        if fait['type']!='carte':continue
        carte=_lire(job,dossier,fait)
        if carte:sortie.append({'type':fait['type'],'nom':fait['nom'],'donnees':carte,'lignes':lignes(carte)})
    return sortie


def graphiques(job,dossier):
    """Les graphiques validés, dessinés : SVG, légende et table des données. Même contrôle d'empreinte que la carte."""
    sortie=[]
    for fait in (job.get('rendus') or {}).get('faits',[]):
        if fait['type']!='graphiques':continue
        donnees=_lire(job,dossier,fait)
        for g in (donnees or {}).get('graphiques',[]):
            sortie.append({'titre':g['titre'],'type':g['type'],'unite':g['unite'],'note':g['note'],'sources':g['sources'],'svg':rg.dessiner(g),'legende':[s['nom'] for s in rg.legende(g)],'table':rg.table(g)})
    return sortie


def erreurs(job):
    return (job.get('rendus') or {}).get('erreurs',[])


GENRE_NOM={'accueil':'accueil','mere':'page mère','fille':'page fille','article':'article','page':'page','etape':'étape','element':'élément','groupe':'regroupement'}


def releve(job,dossier):
    """Pour le contrôle qualité : le contenu de la carte en texte, et ses erreurs."""
    donnees=job.get('rendus')
    if not donnees:return ''
    bloc='\n## Rendus à contrôler (dessinés par l’Atelier, vus seulement par l’humain)\n'
    for fait in donnees['faits']:
        carte=_lire(job,dossier,fait)
        if not carte:continue
        if fait['type']=='graphiques':
            bloc+='graphiques.json, chiffres affichés :\n'+rg.releve(carte)[:6000]+'\n';continue
        if fait['type']=='article':
            bloc+='articles.json, à contrôler comme le livrable (faits, sources, promesses) ; les contrôles SEO automatiques sont indicatifs :\n'+ra.releve(carte)[:9000]+'\n';continue
        noms={n['id']:n['titre'] for n in carte['noeuds']}
        texte=f"{fait['nom']} : {fait['noeuds']} nœuds, {fait['liens']} liens transversaux. "+' ; '.join(
            n['titre']+' ('+GENRE_NOM[n['genre']]+', '+n['statut']+(', sous '+noms[n['parent']] if n['parent'] else '')+(', sources '+','.join(n['sources']) if n['sources'] else '')+')' for n in carte['noeuds'])
        if carte['liens']:texte+='. Liens : '+' ; '.join(noms[l['de']]+' → '+noms[l['vers']]+(' « '+l['ancre']+' »' if l['ancre'] else '') for l in carte['liens'])
        bloc+=texte[:6000]+'\n'
    for erreur in donnees['erreurs']:bloc+=erreur['nom']+' : refusé, '+erreur['erreur']+'. Un rendu prévu et refusé est un défaut.\n'
    return bloc+'Vérifier que chaque rendu concorde avec le livrable et ses sources : tout chiffre d’un graphique doit figurer dans une source citée. Les rendus citent leurs sources par doc_id seul : leur URL est dans livrable.md.\n'


# Placement dans le texte : l'agent écrit [[graphique-1]], [[carte]] ou [[visuel-1]] seul sur sa ligne.
REPERE=re.compile(r'^[ \t]*\[\[(graphique-[1-9]|carte|visuel-[1-3]|article-[1-4])\]\][ \t]*$',re.M)


def decouper(texte):
    """Rend la suite des morceaux du livrable : ('texte', markdown) et ('rendu', repère). Un repère inconnu est ignoré à l'affichage."""
    morceaux,debut=[],0
    for t in REPERE.finditer(texte or ''):
        if texte[debut:t.start()].strip():morceaux.append(('texte',texte[debut:t.start()]))
        morceaux.append(('rendu',t.group(1)));debut=t.end()
    if (texte or '')[debut:].strip():morceaux.append(('texte',texte[debut:]))
    return morceaux


def places(texte):
    return {cle for genre,cle in decouper(texte) if genre=='rendu'}


def sans_reperes(texte):
    """Le texte sans les repères, pour le contrôle et les vues qui n'insèrent pas les rendus."""
    return REPERE.sub('',texte or '')
