"""Rendus de mission choisis au cadrage. L'agent fournit des données, l'Atelier les dessine : aucun code d'agent n'est affiché.

Lot 1 : la carte interactive (arborescence, cocon sémantique, parcours, organisation).
"""
from hashlib import sha256
import json
from pathlib import Path
import re

CATALOGUE={'carte':'carte interactive'}
FICHIER={'carte':'carte.json'}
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
'''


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
    return CONSIGNE if 'carte' in prevus(cadrage) and role in {'WRITER','RESEARCH'} else ''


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
            carte=valider_carte(json.loads(chemin.read_text()))
            chemin.write_text(json.dumps(carte,ensure_ascii=False,indent=1)+'\n');chemin.chmod(0o600)
            faits.append({'type':rendu,'nom':chemin.name,'sha256':sha256(chemin.read_bytes()).hexdigest(),'noeuds':len(carte['noeuds']),'liens':len(carte['liens'])})
        except (RenduRefuse,OSError,UnicodeError,ValueError) as exc:
            erreurs.append({'type':rendu,'nom':chemin.name,'erreur':str(exc) if isinstance(exc,RenduRefuse) else 'JSON illisible'})
    job['rendus']={'prevus':attendus,'faits':faits,'erreurs':erreurs}


def _lire(job,dossier,fait):
    chemin=Path(dossier)/'execution'/fait['nom']
    try:
        if chemin.is_symlink() or sha256(chemin.read_bytes()).hexdigest()!=fait['sha256']:return None
        return json.loads(chemin.read_text())
    except (OSError,ValueError):return None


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
        carte=_lire(job,dossier,fait)
        if carte:sortie.append({'type':fait['type'],'nom':fait['nom'],'donnees':carte,'lignes':lignes(carte)})
    return sortie


def erreurs(job):
    return (job.get('rendus') or {}).get('erreurs',[])


GENRE_NOM={'accueil':'accueil','mere':'page mère','fille':'page fille','article':'article','page':'page','etape':'étape','element':'élément'}


def releve(job,dossier):
    """Pour le contrôle qualité : le contenu de la carte en texte, et ses erreurs."""
    donnees=job.get('rendus')
    if not donnees:return ''
    bloc='\n## Carte à contrôler (dessinée par l’Atelier, vue seulement par l’humain)\n'
    for fait in donnees['faits']:
        carte=_lire(job,dossier,fait)
        if not carte:continue
        noms={n['id']:n['titre'] for n in carte['noeuds']}
        texte=f"{fait['nom']} : {fait['noeuds']} nœuds, {fait['liens']} liens transversaux. "+' ; '.join(
            n['titre']+' ('+GENRE_NOM[n['genre']]+', '+n['statut']+(', sous '+noms[n['parent']] if n['parent'] else '')+(', sources '+','.join(n['sources']) if n['sources'] else '')+')' for n in carte['noeuds'])
        if carte['liens']:texte+='. Liens : '+' ; '.join(noms[l['de']]+' → '+noms[l['vers']]+(' « '+l['ancre']+' »' if l['ancre'] else '') for l in carte['liens'])
        bloc+=texte[:6000]+'\n'
    for erreur in donnees['erreurs']:bloc+=erreur['nom']+' : refusée, '+erreur['erreur']+'. Une carte prévue et refusée est un défaut.\n'
    return bloc+'Vérifier que la carte concorde avec le livrable et ses sources. Elle cite ses sources par doc_id seul : leur URL est dans livrable.md.\n'
