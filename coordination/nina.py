"""« Demander à Nina » : une question SEO, une réponse sourcée sur le cerveau, sans le circuit d'une mission.

1. Un aiguillage déterministe choisit les outils SEO utiles (pages, mots-clés, silos et intentions repérés dans la question).
2. Leurs résultats forment un dossier borné ; un seul appel Codex isolé (même moteur et même fermeture que l'analyste du lundi) rédige.
3. Si Nina juge qu'il lui manque un résultat, elle peut demander jusqu'à trois outils de plus, une seule fois.
4. Chaque nombre de la réponse est recherché dans le dossier : ce qui n'y figure pas est signalé.
Rien n'est publié ; aucune donnée ne quitte la machine hors de l'appel au moteur.
"""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import threading
import uuid

from coordination import cerveau, outils_seo as o
from coordination.referentiel import cle

ROOT = Path(__file__).resolve().parents[1]
TRAVAIL = cerveau.DOSSIER / 'nina'
PROFIL = ROOT / 'agents/metiers/SEO.md'
MAX_APPELS, MAX_PAR_RESULTAT, MAX_DOSSIER = 8, 12000, 32000
DATES = 'Architecture (site-architecture.json) du 3 novembre 2026 ; classeur, exports Semrush et audit du site actuel des 27 et 28 octobre 2026.'
ABSENTES = 'Search Console, Google Analytics, catalogue produits (prix, compositions), suivi de position : non encore branchés.'
SCHEMA = {'type': 'object', 'additionalProperties': False, 'required': ['reponse', 'bonnes_pratiques', 'sources', 'donnees_manquantes', 'outils_supplementaires'],
          'properties': {'reponse': {'type': 'string'}, 'bonnes_pratiques': {'type': 'string'}, 'sources': {'type': 'array', 'items': {'type': 'string'}},
                         'donnees_manquantes': {'type': 'array', 'items': {'type': 'string'}},
                         'outils_supplementaires': {'type': 'array', 'items': {'type': 'object', 'additionalProperties': False, 'required': ['outil', 'parametres_json'],
                                                                                'properties': {'outil': {'type': 'string'}, 'parametres_json': {'type': 'string'}}}}}}
TABLE = '''CREATE TABLE IF NOT EXISTS nina_echange(id TEXT PRIMARY KEY, question TEXT NOT NULL, statut TEXT NOT NULL, reponse TEXT, sources TEXT, manquantes TEXT,
  appels TEXT, chiffres_non_retrouves TEXT, usage TEXT, debut TEXT NOT NULL, fin TEXT, erreur TEXT)'''
# Ajoutées après coup : suivi en direct (journal des étapes), réponses gardées et avis de l'utilisateur.
COLONNES = {'bonnes_pratiques': 'TEXT', 'journal': 'TEXT', 'gardee': 'INTEGER NOT NULL DEFAULT 0', 'avis': 'TEXT', 'remarque': 'TEXT', 'avis_le': 'TEXT'}
AVIS = {'utile': 'Utile', 'a_revoir': 'À revoir'}
VERROU = threading.Lock()

# Questions de placement et d'optimisation d'une page : règles des gabarits, plus une page en exemple si aucune n'est citée.
PLACEMENT = r'combien de fois|densite|repetition|repeter (le|mon|ce) mot|occurrence|\btitle\b|\bh1\b|\bh2\b|balise|meta description|emplacement|ou placer|ou mettre|mot cle principal|optimis'
# Intentions repérées par mots (question normalisée) → outils à appeler.
INTENTIONS = [
    (r'orphelin|aucun lien entrant|sans lien entrant|pas de lien entrant', [('orphelines', {})]), (r'profondeur|nombre de clics|clics depuis', [('profondeur', {})]),
    (r'pagerank|force des liens|jus|plus de liens', [('pagerank', {})]), (r'hors silo|entre silos|deux silos|inter silo|relient .*silos', [('liens_hors_silo', {})]),
    (r'maillage|regle|gabarit|lien', [('regles', {})]), (r'cannibal|meme mot cle|doublon', [('cannibalisation', {})]),
    (r'concurren|tout bon|toutetbon|firmin|giry|tableaux paris', [('concurrents', {}), ('concurrent_sans_page', {'limite': 25})]),
    (r'audit|technique|erreur|probleme|site actuel|dupliqu|manquant', [('audit_site', {})]), (r'redirection|301|ancien site|migration', [('redirections_a_prevoir', {})]),
    (r'sans page|aucune page|n ont pas de page|opportunit|manque|nouveau mot|nouvelles pages|creer des pages|idee', [('mots_cles_sans_page', {'limite': 25})]),
    (r'keyword gap|\bgap\b', [('concurrent_sans_page', {'limite': 25})]), (r'catalogue', [('silos', {})]),
    (r'pilier', [('pages', {'niveau': 'Pilier'}), ('silos', {})]), (r'vision|long terme|plus tard|futur', [('pages', {'statut': 'vision'})]),
    (r'phase 1', [('pages', {'phase': 'Phase 1'})]), (r'phase 2', [('pages', {'phase': 'Phase 2'})]),
    (r'blog|article|guide', [('pages', {'type_page': 'guide'}), ('mots_cles_sans_page', {'intention': 'Informational', 'limite': 20})]),
    (r'\bsilo|combien de pages|nombre de pages', [('silos', {})]), (r'decision|decide|tranche', [('decisions_mots_cles', {})]), (r'accueil|home', [('plan_page', {'route': '/'})]),
    (r'clic|impression|position|trafic|search console|google|visibilite|performance|baisse|progress', [('performances_google', {})]),
    (r'mesure|effet|resultat de|depuis la publication|modification', [('mesures_modifications', {})]),
]
INTENTIONS_SEMRUSH = {'transaction': 'Transactional', 'information': 'Informational', 'commercial': 'Commercial', 'navigation': 'Navigational'}
DOMAINES = {'tout bon': 'toutetbon.fr', 'toutetbon': 'toutetbon.fr', 'firmin': 'firmin-traiteur.com', 'giry': 'giry-traiteur.com', 'tableaux paris': 'tableauxparis.com'}


def connecter():
    db = cerveau.connecter(cerveau.BASE);db.execute(TABLE)  # lu à l’appel : les tests remplacent BASE
    presentes = {r[1] for r in db.execute('PRAGMA table_info(nina_echange)')}
    for nom, genre in COLONNES.items():
        if nom not in presentes:
            db.execute(f'ALTER TABLE nina_echange ADD COLUMN {nom} {genre}')
    return db


def maintenant():
    return datetime.now(timezone.utc).isoformat()


def resume(sortie):
    """Ce qu'un outil a rapporté, en quelques mots, pour le suivi en direct."""
    if isinstance(sortie, dict) and sortie.get('erreur'):
        return 'erreur : ' + str(sortie['erreur'])[:80]
    if isinstance(sortie, list):
        return resultats(f'{len(sortie)} résultats')
    if isinstance(sortie, dict):
        listes = [v for v in sortie.values() if isinstance(v, list)]
        return resultats(f'{len(listes[0])} résultats') if listes else '1 fiche'
    return 'résultat lu'


def aiguiller(question, chemin=None):
    """Les appels d'outils utiles à la question, sans modèle : entités citées puis intentions."""
    q = cle(question)
    appels = []

    def ajouter(outil, parametres):
        if (outil, parametres) not in appels and len(appels) < MAX_APPELS:
            appels.append((outil, parametres))
    routes = re.findall(r'/[a-z0-9][a-z0-9\-/]*', question.lower())
    for r in routes:
        ajouter('ancres_vers' if 'ancre' in q else 'plan_page', {'route': r})
    with cerveau.connecter(chemin or cerveau.BASE) as db:
        pages = db.execute('SELECT route, titre, mot_cle FROM ref_page').fetchall()
        portes = [r[0] for r in db.execute('SELECT DISTINCT porte FROM ref_page WHERE porte IS NOT NULL')]
        silos = db.execute('SELECT id, nom FROM ref_silo').fetchall()
        mots = [r[0] for r in db.execute("SELECT cle FROM ref_mot_cle WHERE pertinence != 'hors_sujet' AND instr(cle, ' ') > 0")]
    # Pages citées par leur titre ou leur mot-clé : les plus longues correspondances d'abord.
    citees = sorted({(len(c), p['route']) for p in pages for c in (cle(p['titre']), cle(p['mot_cle'])) if len(c.split()) >= 2 and f' {c} ' in f' {q} '}, reverse=True)
    for _, r in citees[:3]:
        ajouter('plan_page', {'route': r})
    citations = re.findall(r'[«"“]\s*([^»"”]+?)\s*[»"”]', question)
    for porte in portes:  # « porte Support », « À bord » : les pages de cette entrée du site
        if cle(porte) in [cle(c) for c in citations] or (f'porte {cle(porte)}' in q):
            ajouter('pages', {'porte': porte})
    for texte in citations:
        if cle(texte) not in [cle(p) for p in portes]:
            ajouter('mot_cle', {'texte': texte})
    filtres = filtres_mots_cles(q)
    if filtres:  # sans page seulement si la question le demande ; sinon tous les mots-clés, placés compris
        ajouter('mots_cles_sans_page' if re.search(r'sans page|aucune page|pas de page', q) else 'mots_cles', {**filtres, 'limite': 25})
    for c in sorted((m for m in mots if f' {m} ' in f' {q} '), key=len, reverse=True)[:3]:
        ajouter('mot_cle', {'texte': c})
    for s in silos:
        if cle(s['nom']) in q or (len(s['id']) > 4 and s['id'] in q):
            ajouter('pages', {'silo': s['id']})
    for nom, domaine in DOMAINES.items():
        if nom in q:
            ajouter('concurrent_sans_page', {'domaine': domaine, 'limite': 25});ajouter('pages_concurrentes', {'domaine': domaine})
    intention = False
    for motif, outils in INTENTIONS:
        if re.search(motif, q):
            intention = True
            for outil, parametres in outils:
                ajouter(outil, parametres)
    if re.search(PLACEMENT, q) and not intention:  # question de placement qu'aucun autre sujet (audit, concurrence…) ne couvre
        ajouter('regles', {})
        exemple = None if any(a == 'plan_page' for a, _ in appels) else page_exemple(chemin)
        if exemple:  # aucune page citée : une vraie page sert d'exemple chiffré
            ajouter('plan_page', {'route': exemple})
    if not appels:
        ajouter('silos', {});ajouter('pages', {'type_page': 'pillar'})
    # Toujours, en dernier : la recherche dans les fiches rattrape les formulations approximatives.
    ajouter('rechercher', {'question': question, 'limite': 8})
    return appels


def page_exemple(chemin=None):
    """Le pilier d'offre à construire au plus fort volume, porte « À terre » (priorité SEO de l'utilisateur), Phase 1 d'abord :
    l'exemple donné quand la question ne cite aucune page. Les guides sont écartés : ce sont des pages de conseil."""
    with cerveau.connecter(chemin or cerveau.BASE) as db:
        ligne = db.execute("SELECT route FROM ref_page WHERE niveau='Pilier' AND statut='a_construire' AND type != 'guide' "
                           "ORDER BY porte != 'À terre', phase IS NULL, phase, volume DESC LIMIT 1").fetchone()
    return ligne[0] if ligne else None


def filtres_mots_cles(q):
    """Filtres chiffrés lus dans la question normalisée : intention, KD maximal, volume minimal."""
    filtres = {}
    for mot, intention in INTENTIONS_SEMRUSH.items():
        if re.search(rf'intention {mot}|{mot}nel', q):
            filtres['intention'] = intention
    kd = re.search(r'\bkd\b\D{0,25}?(moins de|inferieur a|sous|au plus|maximum|max)\s*(\d+)', q)
    if kd:
        filtres['kd_max'] = int(kd.group(2)) - (1 if kd.group(1) in ('moins de', 'inferieur a', 'sous') else 0)
    volume = re.search(r'(plus de|au moins|superieur a|minimum)\s*(\d[\d ]*\d|\d)\s*(recherches|de volume|par mois)', q)
    if volume:
        filtres['volume_min'] = int(volume.group(2).replace(' ', ''))
    return filtres


def executer(appels, chemin=None, suivre=None):
    """Exécute les outils ; chaque résultat est borné pour garder le dossier lisible et économe."""
    resultats = []
    suivre = suivre or (lambda *a, **k: None)
    for outil, parametres in appels:
        if outil not in o.OUTILS:
            resultats.append({'outil': outil, 'parametres': parametres, 'resultat': {'erreur': 'outil inconnu'}})
            suivre('outil', outil, outil=outil, parametres=parametres, resume='outil inconnu', erreur=True);continue
        try:
            sortie = o.OUTILS[outil][0](**parametres, **({'chemin': chemin} if chemin else {}))
        except (TypeError, ValueError) as exc:
            sortie = {'erreur': str(exc)}
        texte = json.dumps(sortie, ensure_ascii=False, default=str)
        suivre('outil', outil, outil=outil, parametres=parametres, resume=resume(sortie), erreur=isinstance(sortie, dict) and bool(sortie.get('erreur')))
        resultats.append({'outil': outil, 'parametres': parametres, 'resultat': texte if len(texte) <= MAX_PAR_RESULTAT else texte[:MAX_PAR_RESULTAT] + ' …[tronqué]'})
    return resultats


def dossier(resultats):
    """Le dossier borné : si les résultats dépassent la place, les plus longs sont raccourcis d'abord,
    pour que chaque outil (la recherche, appelée en dernier, comprise) garde sa part."""
    titres = [f"### {r['outil']}({json.dumps(r['parametres'], ensure_ascii=False)})" for r in resultats]
    corps = [r['resultat'] if isinstance(r['resultat'], str) else json.dumps(r['resultat'], ensure_ascii=False) for r in resultats]
    place = MAX_DOSSIER - sum(len(t) + 2 for t in titres)
    plafond = max((len(c) for c in corps), default=0)
    while plafond > 500 and sum(min(len(c), plafond) for c in corps) > place:
        plafond = int(plafond * 0.9)
    corps = [c if len(c) <= plafond else c[:plafond] + ' …[tronqué]' for c in corps]
    return '\n\n'.join(f'{t}\n{c}' for t, c in zip(titres, corps))[:MAX_DOSSIER]


def donnees_absentes():
    """Ce qui manque vraiment, au moment de la question : Search Console disparaît de la liste dès qu'elle a des données."""
    from coordination import google_seo
    try:
        branchee = bool(google_seo.etat()['lignes'])
    except Exception:
        branchee = False
    return ('' if branchee else 'Search Console, Google Analytics, ') + 'catalogue produits (prix, compositions), suivi de position : non encore branchés.'


def consigne(question, texte_dossier, deuxieme_tour=False):
    profil = PROFIL.read_text() if PROFIL.is_file() else ''
    decisions = '\n'.join('- ' + t for t in o.consignes_utilisateur()) or '- aucune'
    catalogue = '\n'.join(f'- {nom}({signature(fonction)}) : {desc}' for nom, (fonction, desc) in o.OUTILS.items())
    return f'''Tu es Nina, experte SEO de La Belle Table (traiteur haut de gamme, de Monaco à Saint-Tropez). Tu réponds à une question du responsable.

{profil}

## Règles de réponse
- « reponse » s'appuie uniquement sur le dossier ci-dessous : ce sont les résultats exacts des outils sur le cerveau SEO (architecture validée, données Semrush, audit du site actuel, Search Console).
- « bonnes_pratiques » porte ton savoir d'experte SEO quand la question appelle une bonne pratique générale que le dossier ne fixe pas (nombre de répétitions, emplacements, balises, longueur, données structurées…) : réponse franche et concrète, en Markdown, 150 mots au plus ; un ordre de grandeur d'usage est permis s'il est présenté comme tel, jamais comme une donnée de La Belle Table ni comme une règle de Google. Dans « reponse », applique alors cette pratique aux données du dossier (page, mot-clé principal, variantes, H1, placements prévus) au lieu de dire seulement que le dossier ne fixe rien. Si la question ne porte que sur les données, laisse « bonnes_pratiques » vide.
- N'écris aucun chiffre (volume, KD, position, trafic, nombre de pages) qui ne figure pas dans le dossier. Pas d'estimation présentée comme un fait.
- Dates des données : {DATES}
- Distingue le site à construire (statut a_construire), la vision long terme (statut vision) et le site actuel (audit).
- L'architecture validée fait référence : donne d'abord ce qu'elle prévoit (H1, bouton, page, emplacement), puis, seulement si tu la contestes, ta recommandation présentée comme telle.
- Quand tu listes des pages, des piliers ou des silos, regroupe-les par phase de lancement (Phase 1 d'abord : les prioritaires ; puis Phase 2 : les secondaires ; puis sans phase) et, dans chaque groupe, par volume décroissant. Indique la phase de chacun.
- Pour les piliers et les silos, le statut du silo prime : ceux d'un silo en statut vision forment un dernier groupe « Plus tard (vision long terme) », listé avec les mêmes colonnes, quelle que soit leur phase ; ne les écarte pas.
- Un placement au statut « remplace » n'est plus actif : le mot-clé vit sur sa page dédiée (page_propre), c'est elle qu'il faut citer en premier.
- Les recommandations sont des hypothèses argumentées ; dis ce qui demanderait une donnée absente. Données absentes : {donnees_absentes()}
- Cite tes sources dans « sources » : outil et élément (route, mot-clé, domaine).
- Réponse en français, en Markdown, structurée et concise (350 mots au plus), d'abord la réponse directe, puis le détail utile.
- {"Deuxième tour : réponds maintenant avec ce dossier, outils_supplementaires doit être vide." if deuxieme_tour else "S'il manque un résultat qu'un outil du catalogue fournirait, demande-le dans outils_supplementaires (3 au plus, parametres_json en JSON avec les noms de paramètres exacts du catalogue) et réponds au mieux en attendant."}

## Décisions de l'utilisateur (elles font foi, applique-les sans les discuter)
{decisions}

## Catalogue des outils
{catalogue}

## Question
{question}

## Dossier
{texte_dossier}
'''


def signature(fonction):
    """Paramètres d'un outil tels que Nina doit les écrire (le chemin de la base est interne)."""
    import inspect
    return ', '.join(n + ('' if p.default is inspect.Parameter.empty else '=' + json.dumps(p.default, ensure_ascii=False))
                     for n, p in inspect.signature(fonction).parameters.items() if n != 'chemin')


def appeler_codex(texte, format_reponse=None):
    """Un appel isolé : aucun réseau, aucune écriture hors d'un dossier jetable, réponse au format imposé (SCHEMA par défaut)."""
    from coordination import bilan, isolation
    TRAVAIL.mkdir(mode=0o700, parents=True, exist_ok=True);dossier_travail = TRAVAIL / uuid.uuid4().hex;dossier_travail.mkdir(mode=0o700)
    try:
        schema = dossier_travail / 'schema.json';schema.write_text(json.dumps(format_reponse or SCHEMA));sortie = dossier_travail / 'reponse.json'
        fin = subprocess.run(bilan.args_codex(dossier_travail, schema, sortie), input=texte, capture_output=True, text=True, timeout=600, env=isolation.clean_environment(os.environ))
        usage = {}
        for ligne in fin.stdout.splitlines():
            try:
                evenement = json.loads(ligne)
            except ValueError:
                continue
            if evenement.get('type') == 'turn.completed':
                usage = evenement.get('usage') or {}
        if fin.returncode != 0 or not sortie.is_file():
            raise ValueError('réponse Codex interrompue')
        return json.loads(sortie.read_text()), usage
    finally:
        shutil.rmtree(dossier_travail, ignore_errors=True)


NOMBRE = re.compile(r'(?<![\w/])\d[\d \xa0 ]*(?:[.,]\d+)?')


def chiffres_non_retrouves(reponse, texte_dossier):
    """Les nombres de la réponse absents du dossier (écritures « 1 300 », « 1300 », « 1300.0 » comprises)."""
    present = set()
    for n in NOMBRE.findall(texte_dossier):
        brut = re.sub(r'[ \xa0 ]', '', n).replace(',', '.')
        present.add(brut);present.add(brut.split('.')[0] if brut.endswith('.0') else brut)
    manquants = []
    for n in NOMBRE.findall(reponse):
        brut = re.sub(r'[ \xa0 ]', '', n).replace(',', '.').rstrip('.')
        if len(brut.replace('.', '')) < 2:
            continue  # les petits entiers (1 à 9) servent à numéroter et compter : non vérifiés
        if brut not in present and brut + '.0' not in present:
            manquants.append(n.strip())
    return sorted(set(manquants))


def repondre(question, appeler=None, chemin=None, suivre=None):
    """La réponse complète, vérifiée. Rend aussi les appels faits et la consommation cumulée.
    `suivre(etape, texte, **details)` reçoit chaque étape au moment où elle se produit (suivi en direct)."""
    appeler = appeler or appeler_codex
    suivre = suivre or (lambda *a, **k: None)
    appels = aiguiller(question, chemin)
    suivre('aiguillage', f'{len(appels)} outil(s) choisi(s) sans modèle', appels=[{'outil': a, 'parametres': p} for a, p in appels])
    resultats = executer(appels, chemin, suivre)
    texte = dossier(resultats)
    suivre('redaction', 'Codex rédige la réponse à partir du dossier', tour=1, taille=len(texte))
    brut, usage = appeler(consigne(question, texte))
    supplementaires = []
    for demande in brut.get('outils_supplementaires', [])[:3]:
        try:
            parametres = json.loads(demande.get('parametres_json') or '{}')
        except ValueError:
            parametres = {}
        if demande.get('outil') in o.OUTILS and isinstance(parametres, dict) and (demande['outil'], parametres) not in appels:
            supplementaires.append((demande['outil'], parametres))
    if supplementaires:
        suivre('complement', f'Nina demande {len(supplementaires)} outil(s) de plus', appels=[{'outil': a, 'parametres': p} for a, p in supplementaires])
        appels += supplementaires;resultats += executer(supplementaires, chemin, suivre)
        texte = dossier(resultats)
        suivre('redaction', 'Second tour : Codex reprend avec le dossier complété', tour=2, taille=len(texte))
        brut, usage2 = appeler(consigne(question, texte, deuxieme_tour=True))
        usage = {k: (usage.get(k) or 0) + (usage2.get(k) or 0) for k in set(usage) | set(usage2)}
    douteux = chiffres_non_retrouves(brut.get('reponse', ''), dossier(resultats) + '\n' + DATES)
    suivre('verification', f'{len(douteux)} chiffre(s) absent(s) des données' if douteux else 'Tous les chiffres figurent dans les données', douteux=len(douteux))
    return {'reponse': brut.get('reponse', '').strip(), 'bonnes_pratiques': (brut.get('bonnes_pratiques') or '').strip(), 'sources': brut.get('sources', [])[:20], 'manquantes': brut.get('donnees_manquantes', [])[:10],
            'appels': [{'outil': a, 'parametres': p} for a, p in appels], 'chiffres_non_retrouves': douteux, 'usage': usage}


def demander(question, appeler=None):
    """Enregistre la question et lance la réponse en arrière-plan ; une question à la fois, pour ménager le quota."""
    question = ' '.join(str(question or '').split())[:1500]
    if len(question) < 8:
        raise ValueError('Posez une question complète (8 caractères au moins).')
    with connecter() as db:
        if db.execute("SELECT 1 FROM nina_echange WHERE statut='en_cours'").fetchone():
            raise ValueError('Nina répond déjà à une question : réessayez dans un instant.')
        ident = uuid.uuid4().hex[:12];debut = maintenant()
        journal = [{'etape': 'recue', 'texte': 'Question reçue', 'le': debut}]
        db.execute("INSERT INTO nina_echange(id, question, statut, debut, journal) VALUES(?,?,?,?,?)", (ident, question, 'en_cours', debut, json.dumps(journal, ensure_ascii=False)))
    threading.Thread(target=_traiter, args=(ident, question, appeler, journal), daemon=True).start()
    return ident


def _traiter(ident, question, appeler, journal=None):
    journal = list(journal or [])

    def suivre(etape, texte, **details):
        journal.append({'etape': etape, 'texte': texte, 'le': maintenant(), **details})
        with connecter() as db:
            db.execute('UPDATE nina_echange SET journal=? WHERE id=?', (json.dumps(journal, ensure_ascii=False, default=str), ident))
    with VERROU:
        try:
            r = repondre(question, appeler, suivre=suivre)
            valeurs = ('fait', r['reponse'], r.get('bonnes_pratiques') or None, json.dumps(r['sources'], ensure_ascii=False), json.dumps(r['manquantes'], ensure_ascii=False), json.dumps(r['appels'], ensure_ascii=False),
                       json.dumps(r['chiffres_non_retrouves'], ensure_ascii=False), json.dumps(r['usage']), None)
        except Exception as exc:  # l'erreur est montrée telle quelle, la question reste
            valeurs = ('echec', None, None, None, None, None, None, None, type(exc).__name__ + ' : ' + str(exc)[:300])
        journal.append({'etape': 'fait' if valeurs[0] == 'fait' else 'echec', 'texte': 'Réponse prête' if valeurs[0] == 'fait' else valeurs[-1], 'le': maintenant()})
        with connecter() as db:
            db.execute('UPDATE nina_echange SET journal=? WHERE id=?', (json.dumps(journal, ensure_ascii=False, default=str), ident))
            db.execute('UPDATE nina_echange SET statut=?, reponse=?, bonnes_pratiques=?, sources=?, manquantes=?, appels=?, chiffres_non_retrouves=?, usage=?, erreur=?, fin=? WHERE id=?',
                       (*valeurs, datetime.now(timezone.utc).isoformat(), ident))


def _lire(l):
    for champ in ('sources', 'manquantes', 'appels', 'chiffres_non_retrouves', 'usage', 'journal'):
        l[champ] = json.loads(l[champ]) if l.get(champ) else ([] if champ != 'usage' else {})
    u = l['usage'];l['tokens'] = (u.get('input_tokens') or 0) + (u.get('output_tokens') or 0)
    fin = datetime.fromisoformat(l['fin']) if l.get('fin') else datetime.now(timezone.utc)
    l['duree_s'] = max(0, round((fin - datetime.fromisoformat(l['debut'])).total_seconds()))
    l['gardee'] = bool(l.get('gardee'))
    l['extrait'] = ' '.join(re.sub(r'[#|]+', ' ', re.sub(r'\*\*|[*`>]', '', l.get('reponse') or '')).split())[:220]
    return l


def echanges(limite=30):
    """Les réponses gardées d'abord (toutes), puis les plus récentes."""
    with connecter() as db:
        gardees = [dict(r) for r in db.execute('SELECT * FROM nina_echange WHERE gardee=1 ORDER BY debut DESC')]
        recentes = [dict(r) for r in db.execute('SELECT * FROM nina_echange WHERE gardee=0 ORDER BY debut DESC LIMIT ?', (limite,))]
    return [_lire(l) for l in gardees + recentes]


def echange(ident):
    with connecter() as db:
        ligne = db.execute('SELECT * FROM nina_echange WHERE id=?', (str(ident),)).fetchone()
    return _lire(dict(ligne)) if ligne else None


def garder(ident, oui=True):
    with connecter() as db:
        if not db.execute('UPDATE nina_echange SET gardee=? WHERE id=?', (1 if oui else 0, str(ident))).rowcount:
            raise ValueError('Question introuvable.')


def donner_avis(ident, avis, remarque=''):
    """L'avis de l'utilisateur sur une réponse : il reste une trace, il ne change ni les consignes ni le cerveau."""
    if avis not in AVIS and avis != '':
        raise ValueError('Avis inconnu.')
    with connecter() as db:
        if not db.execute("UPDATE nina_echange SET avis=?, remarque=?, avis_le=? WHERE id=? AND statut='fait'",
                          (avis or None, ' '.join(str(remarque or '').split())[:500] or None, maintenant() if avis else None, str(ident))).rowcount:
            raise ValueError('Seule une réponse terminée reçoit un avis.')


def parcours(e):
    """Les étapes de la question, lues dans son journal (jamais estimées), au format du parcours d'une mission."""
    j = e.get('journal') or []
    vues = [x['etape'] for x in j]
    second = 'complement' in vues
    noms = ['Question reçue', 'Aiguillage', 'Outils consultés', 'Rédaction Codex'] + (['Second tour'] if second else []) + ['Vérification', 'Réponse prête']
    fin = len(noms) - 1
    if e['statut'] == 'fait':
        return [{'nom': n, 'etat': 'fait'} for n in noms]
    position = 1
    for x in j:  # l'étape en cours est celle que le dernier événement a ouverte
        etape = x['etape']
        position = {'recue': 1, 'aiguillage': 2, 'outil': max(position, 2), 'complement': 4, 'verification': fin - 1}.get(etape, position)
        if etape == 'redaction':
            position = 4 if x.get('tour') == 2 else 3
    etat = 'echec' if e['statut'] == 'echec' else 'en_cours'
    if e['statut'] == 'echec' and not j:
        position = 3
    return [{'nom': n, 'etat': 'fait' if i < position else etat if i == position else 'futur'} for i, n in enumerate(noms)]


# Noms lisibles des outils pour le suivi ; le nom technique reste en info-bulle.
LIBELLES = {'trouver_page': 'Retrouver une page', 'plan_page': 'Fiche de la page', 'pages': 'Pages du plan', 'silos': 'Silos et piliers', 'decisions_mots_cles': 'Décisions sur les mots-clés',
            'mot_cle': 'Fiche du mot-clé', 'mots_cles': 'Mots-clés', 'mots_cles_sans_page': 'Mots-clés sans page', 'cannibalisation': 'Cannibalisation', 'concurrents': 'Concurrents comparés',
            'concurrent_sans_page': 'Mots-clés des concurrents absents chez nous', 'pages_concurrentes': "Pages fortes d'un concurrent", 'audit_site': 'Audit du site actuel',
            'redirections_a_prevoir': 'Redirections à prévoir', 'regles': 'Règles de maillage', 'profondeur': 'Profondeur de clic', 'orphelines': 'Pages orphelines',
            'pagerank': 'Force des liens internes', 'liens_hors_silo': 'Liens entre silos', 'ancres_vers': 'Ancres vers la page', 'performances_google': 'Search Console',
            'mesures_modifications': 'Effet des modifications', 'rechercher': 'Recherche dans les fiches'}
CACHES = {'limite', 'question', 'iterations', 'amortissement', 'chemin'}


def precision(parametres):
    """Les paramètres d'un outil en clair : « porte « terre » · volume ≥ 210 »."""
    morceaux = []
    for k, v in (parametres or {}).items():
        if v in (None, '', False, 0) or k in CACHES:
            continue
        morceaux.append({'route': str(v), 'porte': f'porte « {v} »', 'silo': f'silo {v}', 'texte': f'« {v} »', 'volume_min': f'volume ≥ {v}', 'kd_max': f'KD ≤ {v}',
                         'domaine': str(v), 'jours': f'{v} derniers jours', 'statut': {'a_construire': 'à construire'}.get(v, str(v)), 'pertinence': {'pertinent': 'pertinents'}.get(v, str(v)),
                         'sans_page': 'sans page', 'inclure_hors_sujet': 'hors sujet compris', 'intention': str(v).lower()}.get(k, f'{k} {v}'))
    return ' · '.join(morceaux)


def resultats(texte):
    """« 14 élément(s) » (ancien format) ou « 14 résultats » → libellé accordé."""
    m = re.fullmatch(r'(\d+) (?:élément\(s\)|résultats?)', texte or '')
    if not m:
        return texte or ''
    n = int(m.group(1))
    return 'aucun résultat' if n == 0 else '1 résultat' if n == 1 else f'{n} résultats'


def en_direct(e, maintenant_utc=None):
    """La frise du travail de Nina, par phases (outils rangés sous la phase qui les a appelés), et ce qu'elle fait maintenant."""
    j = e.get('journal') or []
    debut = datetime.fromisoformat(e['debut']);present = maintenant_utc or datetime.now(timezone.utc)
    secondes = lambda x: round((datetime.fromisoformat(x['le']) - debut).total_seconds(), 1)
    titres = {'recue': 'Question reçue', 'aiguillage': 'Choix des outils', 'complement': 'Nina complète son dossier', 'verification': 'Vérification des chiffres', 'fait': 'Réponse prête', 'echec': 'Échec'}
    phases = []
    for i, x in enumerate(j):
        if x['etape'] == 'outil':
            if phases:
                phases[-1]['outils'].append({'outil': x.get('outil'), 'libelle': LIBELLES.get(x.get('outil'), x.get('outil')), 'precision': precision(x.get('parametres')),
                                             'resume': resultats(x.get('resume')), 'erreur': bool(x.get('erreur'))})
            continue
        suivant = next((y for y in j[i + 1:] if y['etape'] != 'outil'), None)
        phase = {'etape': x['etape'], 'titre': titres.get(x['etape'], x.get('texte', '')), 'detail': '', 'a_s': secondes(x), 'duree_s': None, 'etat': 'fait', 'outils': []}
        if x['etape'] == 'aiguillage':
            n = len(x.get('appels') or []);phase['detail'] = f"{n} outil{'s' if n > 1 else ''}, choisis sans modèle"
        elif x['etape'] == 'complement':
            n = len(x.get('appels') or []);phase['detail'] = f"{n} outil{'s' if n > 1 else ''} de plus, demandés par Nina"
        elif x['etape'] == 'redaction':
            phase['titre'] = 'Second tour de rédaction' if x.get('tour') == 2 else 'Rédaction par Codex'
            phase['detail'] = f"dossier de {x.get('taille', 0):,} caractères".replace(',', '\u202f')
            fin = datetime.fromisoformat(suivant['le']) if suivant else (datetime.fromisoformat(e['fin']) if e.get('fin') else present)
            phase['duree_s'] = max(0, round((fin - datetime.fromisoformat(x['le'])).total_seconds()))
            phase['detail'] += (' · depuis ' if not suivant and e['statut'] == 'en_cours' else ' · ') + f"{phase['duree_s']} s"
        elif x['etape'] in ('verification', 'echec'):
            phase['detail'] = x.get('texte', '')
        phases.append(phase)
    if phases and e['statut'] == 'en_cours':
        phases[-1]['etat'] = 'en_cours'
    elif phases and e['statut'] == 'echec':
        phases[-1]['etat'] = 'echec'
    derniere = phases[-1] if phases else None
    nb_outils = sum(len(p['outils']) for p in phases)
    titre, detail = 'Nina lit votre question', 'Elle choisit les outils utiles, sans modèle.'
    if derniere and derniere['etape'] in ('aiguillage', 'complement'):
        titre, detail = 'Nina consulte le cerveau SEO', f'{nb_outils} outil{"s" if nb_outils > 1 else ""} consulté{"s" if nb_outils > 1 else ""} pour l’instant.'
    elif derniere and derniere['etape'] == 'redaction':
        second = derniere['titre'].startswith('Second')
        titre = 'Nina affine sa réponse' if second else 'Nina rédige sa réponse'
        dossier_txt = derniere['detail'].split(' · ')[0]
        detail = (f'Second tour : Codex reprend avec un {dossier_txt}.' if second else f'Codex écrit à partir d’un {dossier_txt}, tiré de {nb_outils} outils.')
    elif derniere and derniere['etape'] == 'verification':
        titre, detail = 'Nina vérifie les chiffres', 'Chaque nombre de la réponse est recherché dans les données consultées.'
    return {'phases': phases, 'titre': titre, 'detail': detail, 'progression': min(95, round(100 * e.get('duree_s', 0) / 75))}


def outils_utilises(e):
    """Les outils consultés, en clair, avec leur résultat quand le journal l'a noté (questions d'avant le 9 novembre : sans résultat)."""
    faits = [x for x in e.get('journal') or [] if x['etape'] == 'outil']
    if faits:
        return [{'outil': x.get('outil'), 'libelle': LIBELLES.get(x.get('outil'), x.get('outil')), 'precision': precision(x.get('parametres')),
                 'resume': resultats(x.get('resume')), 'erreur': bool(x.get('erreur'))} for x in faits]
    return [{'outil': a['outil'], 'libelle': LIBELLES.get(a['outil'], a['outil']), 'precision': precision(a.get('parametres')), 'resume': '', 'erreur': False} for a in e.get('appels') or []]


def markdown(e):
    """La réponse telle qu'on la garde : question, réponse, vérification et sources, en Markdown."""
    lignes = [f"# {e['question']}", '', f"Nina (SEO, La Belle Table) · {e['debut'][:10]}", '', e.get('reponse') or '', '']
    if e.get('bonnes_pratiques'):
        lignes += ['## Bonne pratique SEO générale (connaissance d’experte, pas tirée de vos données)', '', e['bonnes_pratiques'], '']
    lignes.append('Chiffres absents des données consultées : ' + ', '.join(e['chiffres_non_retrouves']) if e['chiffres_non_retrouves'] else 'Tous les chiffres de la réponse figurent dans les données consultées.')
    if e['manquantes']:
        lignes += ['', 'Données manquantes : ' + ' · '.join(e['manquantes'])]
    if e['sources']:
        lignes += ['', '## Sources', *('- ' + s for s in e['sources'])]
    outils = outils_utilises(e)
    if outils:
        lignes += ['', '## Outils consultés', *(f"- {o['libelle']}" + (f" ({o['precision']})" if o['precision'] else '') + (f" : {o['resume']}" if o['resume'] else '') for o in outils)]
    if e.get('avis'):
        lignes += ['', f"Avis : {AVIS[e['avis']]}" + (f" ({e['remarque']})" if e.get('remarque') else '')]
    return '\n'.join(lignes) + '\n'


def activite(jours=30):
    """Pour la page Agents : réponses faites sur la période, dernière réponse, question en cours."""
    from datetime import timedelta
    depuis = (datetime.now(timezone.utc) - timedelta(days=jours)).isoformat()
    with connecter() as db:
        faites, derniere = db.execute("SELECT count(*), max(fin) FROM nina_echange WHERE statut='fait' AND debut >= ?", (depuis,)).fetchone()
        en_cours = db.execute("SELECT id, question FROM nina_echange WHERE statut='en_cours' ORDER BY debut DESC LIMIT 1").fetchone()
        recentes = [dict(r) for r in db.execute("SELECT id, question, statut, fin FROM nina_echange WHERE statut != 'en_cours' AND fin >= ? ORDER BY fin DESC",
                                                ((datetime.now(timezone.utc) - timedelta(minutes=15)).isoformat(),))]
    return {'faites': faites, 'derniere': derniere, 'en_cours': en_cours[1][:80] if en_cours else None, 'en_cours_id': en_cours[0] if en_cours else None, 'recentes': recentes}


def reprendre_interrompues(minutes=15):
    """Une question « en cours » depuis plus de 15 minutes sans traitement actif a perdu son processus (redémarrage du portail)."""
    if VERROU.locked():
        return
    limite = datetime.now(timezone.utc).timestamp() - minutes * 60
    with connecter() as db:
        for ident, debut in db.execute("SELECT id, debut FROM nina_echange WHERE statut='en_cours'").fetchall():
            if datetime.fromisoformat(debut).timestamp() < limite:
                db.execute("UPDATE nina_echange SET statut='echec', erreur='Interrompue : le portail a redémarré pendant la réponse.' WHERE id=?", (ident,))
