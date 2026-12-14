"""Chaîne 3D : d'un dépôt prêt (trois vidéos contrôlées) au modèle, aux fichiers web et AR et aux rendus, puis validation.

Tout tourne sur le Mac, un plateau à la fois, avec les outils de `scan3d/` :
  1. photos   video-vers-photos.swift : 40 photos par tour (120), la plus nette de trois images voisines ;
  2. modèle   reconstruire.swift : Object Capture d'Apple (macOS seulement), détail « full », objet isolé du fond ;
  3. web      vers_web.py (Blender) : GLB allégé (≈ 1,5 Mo, site et AR Android) et USDZ (≈ 3 Mo, AR iPhone/iPad),
              à l'échelle réelle donnée par le labo ;
  4. rendus   mise_en_scene_lbt.py (Blender) : décors crème, yacht et riviera.
Chaque étape écrit dans `chaine.log` du dépôt ; l'état (étape, durées, erreur) est dans `depot.json`.

Rien ne part vers le site : l'utilisateur valide ou refuse sur `/site/3d`. Validé, le modèle et ses rendus sont copiés
dans `Scans 3D/modeles/<plateau>/` (version courante) ; refusé avec un motif, le labo le voit sur le Dépôt 3D.
"""
from datetime import datetime
import json
import os
from pathlib import Path
import platform
import queue
import shutil
import subprocess
import threading

from coordination import chemins, depot3d

ROOT = Path(__file__).resolve().parents[1]
OUTILS = ROOT / 'scan3d'
MODELES = chemins.SCANS3D / 'modeles'
BLENDER = shutil.which('blender') or '/Applications/Blender.app/Contents/MacOS/Blender'
AMBIANCES = ('creme', 'yacht', 'riviera')
ETAPES = (('photos', 'Photos tirées des vidéos'), ('modele', 'Modèle 3D (Object Capture)'), ('web', 'Fichiers web et AR'), ('rendus', 'Rendus La Belle Table'))
DUREE_MAX = {'photos': 900, 'modele': 3600, 'web': 900, 'rendus': 900}
# Cadrages de mise_en_scene_lbt.py : trois-quarts dans la chaîne, les autres à la demande depuis la visionneuse de /site/3d.
ANGLES = (('trois-quarts', 'Trois-quarts'), ('dessus', 'Vue de dessus'), ('rasante', 'Rasante'), ('diagonale', 'Diagonale'), ('gros-plan', 'Gros plan'))


def nom_rendu(ambiance, angle='trois-quarts'):
    return f'{ambiance}.png' if angle == 'trois-quarts' else f'{ambiance}-{angle}.png'


FICHIERS = {'plateau.glb', 'plateau.usdz'} | {nom_rendu(a, c) for a in AMBIANCES for c, _ in ANGLES}  # seuls fichiers servis à la page
PHOTOS = 120  # 40 par tour
DUREES_TYPIQUES = {'photos': 30, 'modele': 300, 'web': 5, 'rendus': 120}  # secondes, deux essais du 14 décembre (M5) : pour estimer le reste
VIGNETTES = 8
_FILE = queue.Queue()
_EN_COURS = set()
_VERROU = threading.Lock()
_TRAVAILLEUR = []


def _maintenant():
    return datetime.now().astimezone().isoformat(timespec='seconds')


def _video(dossier, tour):
    return next(str(dossier / f'{tour}{e}') for e in depot3d.EXTENSIONS if (dossier / f'{tour}{e}').is_file())


def commandes(dossier, longueur):
    """Les commandes de chaque étape, et le fichier que chacune doit produire."""
    bibliotheque = {'SCAN3D_BIBLIOTHEQUE': str(chemins.SCANS3D / 'bibliotheque')}
    taille = [str(longueur)] if longueur else []
    return {
        'photos': ([['swift', str(OUTILS / 'video-vers-photos.swift'), str(dossier / 'photos'), *(_video(dossier, t) for t in depot3d.TOURS), '--par-tour', '40']],
                   dossier / 'photos', {}),
        'modele': ([['swift', str(OUTILS / 'reconstruire.swift'), str(dossier / 'photos'), str(dossier / 'modele.usdz'), '--detail', 'full']],
                   dossier / 'modele.usdz', {}),
        'web': ([[BLENDER, '--background', '--python', str(OUTILS / 'vers_web.py'), '--', str(dossier / 'modele.usdz'), str(dossier / 'plateau.glb'),
                  '--usdz', str(dossier / 'plateau.usdz'), *(['--taille-cm', *taille] if taille else [])]], dossier / 'plateau.usdz', {}),
        'rendus': ([[BLENDER, '--background', '--python', str(OUTILS / 'mise_en_scene_lbt.py'), '--', str(dossier / 'modele.usdz'),
                     str(dossier / 'rendus' / f'{a}.png'), a, *taille] for a in AMBIANCES], dossier / 'rendus' / f'{AMBIANCES[-1]}.png', bibliotheque),
    }


def _noter(did, **champs):
    def changer(depot):
        chaine = depot.setdefault('chaine', {'etapes': {}})
        etape = champs.pop('etape_etat', None)
        if etape:
            chaine.setdefault('etapes', {}).setdefault(etape[0], {}).update(etape[1])
        chaine.update(champs)
    return depot3d.modifier(did, changer)


def demarrer(did):
    """Met un dépôt prêt dans la file (un plateau à la fois) ; sans effet s'il y est déjà."""
    depot3d.lire(did)  # identifiant vérifié avant d'entrer dans la file
    with _VERROU:
        if did in _EN_COURS:
            return False
        _noter(did, etat='attente', etape=None, erreur=None, demande_le=_maintenant(), etapes={})
        _EN_COURS.add(did)
        _FILE.put(did)
        if not _TRAVAILLEUR or not _TRAVAILLEUR[0].is_alive():
            _TRAVAILLEUR[:] = [threading.Thread(target=_travailler, daemon=True, name='chaine3d')]
            _TRAVAILLEUR[0].start()
    return True


def _travailler():
    while True:
        did = _FILE.get()
        if isinstance(did, tuple):  # ('angle', dépôt, ambiance, angle) : un rendu demandé depuis la visionneuse
            _, depot_id, ambiance, angle = did
            try:
                rendre_angle(depot_id, ambiance, angle)
            except Exception as exc:
                try:
                    _noter_angle(depot_id, ambiance, angle, 'echec', f'{type(exc).__name__} : {str(exc)[:200]}')
                except Exception:
                    pass
            continue
        try:
            traiter(did)
        except Exception as exc:  # jamais de travailleur mort : l'erreur est écrite dans le dépôt
            try:
                _noter(did, etat='echec', erreur=f'{type(exc).__name__} : {str(exc)[:300]}', fin=_maintenant())
            except Exception:
                pass
        finally:
            with _VERROU:
                _EN_COURS.discard(did)


def traiter(did, executer=subprocess.run):
    """Les quatre étapes, dans l'ordre ; la première qui échoue arrête la chaîne avec la fin de son journal."""
    depot = depot3d.lire(did)
    dossier = depot3d.DOSSIER / did
    if platform.system() != 'Darwin' or not shutil.which('swift'):
        return _noter(did, etat='echec', erreur='Object Capture demande le Mac (macOS, swift) : la chaîne ne tourne pas sur ce serveur.')
    if depot['etat'] != 'pret':
        return _noter(did, etat='echec', erreur='Les trois vidéos ne sont pas toutes validées.')
    journal = dossier / 'chaine.log'
    _noter(did, etat='en_cours', debut=_maintenant())
    for cle, _ in ETAPES:
        cmds, attendu, env = commandes(dossier, depot.get('longueur_cm'))[cle]
        _noter(did, etape=cle, etape_etat=(cle, {'etat': 'en_cours', 'debut': _maintenant()}))
        if cle == 'photos':
            shutil.rmtree(dossier / 'photos', ignore_errors=True)
        if cle == 'rendus':
            (dossier / 'rendus').mkdir(exist_ok=True)
        debut = datetime.now()
        for cmd in cmds:
            with open(journal, 'a') as f:
                f.write(f'\n== {cle} {_maintenant()} : {" ".join(cmd)}\n');f.flush()
                try:
                    code = executer(cmd, stdout=f, stderr=subprocess.STDOUT, timeout=DUREE_MAX[cle], cwd=str(dossier),
                                    env={**os.environ, **env}).returncode
                except subprocess.TimeoutExpired:
                    code = 'délai dépassé'
            if code != 0:
                break
        ok = code == 0 and attendu.exists()
        _noter(did, etape_etat=(cle, {'etat': 'fini' if ok else 'echec', 'fin': _maintenant(), 'secondes': round((datetime.now() - debut).total_seconds())}))
        if not ok:
            return _noter(did, etat='echec', fin=_maintenant(), erreur=f'Étape « {dict(ETAPES)[cle]} » : {code if code else "fichier absent"}. ' + fin_journal(journal))
    return _noter(did, etat='fini', etape=None, fin=_maintenant())


def fin_journal(journal, lignes=6):
    try:
        utiles = [l.strip() for l in journal.read_text(errors='replace').splitlines() if l.strip() and not l.startswith('== ')]
        return ' | '.join(utiles[-lignes:])[-600:]  # la fin du journal de l'outil, sans les lignes de commande
    except OSError:
        return ''


def vue():
    """Les dépôts pour la page de validation : chaîne (une chaîne « en cours » sans travailleur est interrompue), fichiers."""
    liste = []
    for r in depot3d.lister(30):
        depot = depot3d.lire(r['id'])
        chaine = dict(depot.get('chaine') or {})
        if chaine.get('etat') in ('attente', 'en_cours') and r['id'] not in _EN_COURS:
            chaine['etat'] = 'interrompue'  # Atelier relancé pendant le calcul
        dossier = depot3d.DOSSIER / r['id']
        etapes = [{'cle': c, 'titre': t, **(chaine.get('etapes') or {}).get(c, {})} for c, t in ETAPES]
        nb_photos = len(_photos(dossier))
        liste.append({**r, 'auteur': depot.get('auteur'), 'pret_le': depot.get('pret_le'), 'chaine': chaine, 'etapes': etapes,
                      'nb_photos': nb_photos, 'photos_pretes': nb_photos >= VIGNETTES and etapes[0].get('etat') == 'fini',
                      'validation': depot.get('validation'), 'fichiers': sorted(f for f in FICHIERS if _fichier(dossier, f).is_file()),
                      'poids': {f: round(_fichier(dossier, f).stat().st_size / 1e6, 1) for f in ('plateau.glb', 'plateau.usdz') if _fichier(dossier, f).is_file()}})
    return liste


def _fichier(dossier, nom):
    return dossier / ('rendus/' + nom if nom.endswith('.png') else nom)


def fichier(did, nom):
    """Chemin d'un fichier produit, seulement parmi ceux que la page affiche."""
    if nom not in FICHIERS:
        raise ValueError('Fichier inconnu.')
    depot3d.lire(did)  # vérifie l'identifiant
    chemin = _fichier(depot3d.DOSSIER / did, nom)
    if not chemin.is_file():
        raise ValueError('Fichier absent.')
    return chemin


def a_valider():
    try:
        return sum(1 for d in vue() if d['chaine'].get('etat') == 'fini' and not d['validation'])
    except Exception:
        return 0


def valider(did, par=None):
    """Validation de l'utilisateur : la version courante du plateau est copiée dans Scans 3D/modeles/<plateau>/."""
    depot = depot3d.lire(did)
    if (depot.get('chaine') or {}).get('etat') != 'fini':
        raise ValueError('La chaîne 3D n’est pas terminée pour ce dépôt.')
    dossier = depot3d.DOSSIER / did
    cible = MODELES / depot['plateau']
    provisoire = cible.with_name(cible.name + '.nouveau')
    shutil.rmtree(provisoire, ignore_errors=True)
    provisoire.mkdir(parents=True)
    for nom in FICHIERS:
        source = _fichier(dossier, nom)
        if source.is_file():
            shutil.copy2(source, provisoire / nom)
    (provisoire / 'version.json').write_text(json.dumps({'depot': did, 'plateau': depot['plateau'], 'nom': depot['nom'], 'longueur_cm': depot.get('longueur_cm'),
                                                         'valide_le': _maintenant(), 'par': par}, ensure_ascii=False, indent=1))
    if cible.exists():
        ancien = MODELES / '.anciens' / f"{depot['plateau']}-{datetime.now():%Y%m%d-%H%M%S}"
        ancien.parent.mkdir(parents=True, exist_ok=True)
        os.replace(cible, ancien)
    os.replace(provisoire, cible)
    return depot3d.modifier(did, lambda d: d.update(validation={'decision': 'valide', 'le': _maintenant(), 'par': par}))


def refuser(did, motif, par=None):
    motif = ' '.join((motif or '').split())[:400]
    if len(motif) < 3:
        raise ValueError('Donnez le motif du refus : le labo le lit pour refaire la prise.')
    depot3d.lire(did)
    return depot3d.modifier(did, lambda d: d.update(validation={'decision': 'refuse', 'motif': motif, 'le': _maintenant(), 'par': par}))


def _avancement_modele(journal):
    """Dernier « Avancement : N % » écrit par reconstruire.swift (lignes réécrites avec \\r), lu à la fin du journal."""
    import re
    try:
        with open(journal, 'rb') as f:
            f.seek(0, 2);f.seek(max(0, f.tell() - 4096))
            trouves = re.findall(rb'Avancement :\s*(\d+) %', f.read())
        return int(trouves[-1]) if trouves else 0
    except OSError:
        return 0


def _photos(dossier):
    try:
        return sorted(f.name for f in (dossier / 'photos').iterdir() if f.suffix.lower() in ('.jpg', '.jpeg', '.png', '.heic'))
    except OSError:
        return []


def direct():
    """État léger, relu toutes les 2 s par la page : envoi des vidéos, étape en cours et son avancement, fichiers prêts."""
    liste = []
    for r in depot3d.lister(30):
        try:
            depot = depot3d.lire(r['id'])
        except (OSError, ValueError):
            continue
        dossier = depot3d.DOSSIER / r['id']
        chaine = dict(depot.get('chaine') or {})
        if chaine.get('etat') in ('attente', 'en_cours') and r['id'] not in _EN_COURS:
            chaine['etat'] = 'interrompue'
        etape = chaine.get('etape') if chaine.get('etat') == 'en_cours' else None
        photos = len(_photos(dossier))
        rendus = [a for a in AMBIANCES if (dossier / 'rendus' / f'{a}.png').is_file()]
        avancement = {}
        for cle, _ in ETAPES:
            e = (chaine.get('etapes') or {}).get(cle, {})
            if e.get('etat') == 'fini':
                avancement[cle] = 100
            elif cle == etape:
                avancement[cle] = {'photos': min(99, round(100 * photos / PHOTOS)), 'modele': min(99, _avancement_modele(dossier / 'chaine.log')),
                                   'web': None, 'rendus': round(100 * len(rendus) / len(AMBIANCES))}[cle]
            else:
                avancement[cle] = 0
        angles = {}
        for a in AMBIANCES:
            for c, _ in ANGLES:
                nom = nom_rendu(a, c)
                etat = 'fini' if (dossier / 'rendus' / nom).is_file() else ((depot.get('angles') or {}).get(nom) or {}).get('etat')
                if etat in ('attente', 'en_cours') and (r['id'], nom) not in _ANGLES_DEMANDES:
                    etat = 'echec'  # Atelier relancé pendant le rendu : à redemander
                if etat:
                    angles[nom] = etat
        liste.append({'id': r['id'], 'etat': r['etat'], 'videos': r['videos'], 'validation': (depot.get('validation') or {}).get('decision'), 'angles': angles,
                      'chaine': {'etat': chaine.get('etat'), 'etape': etape, 'debut': chaine.get('debut'), 'erreur': chaine.get('erreur'),
                                 'etapes': {c: {k: v for k, v in (chaine.get('etapes') or {}).get(c, {}).items() if k in ('etat', 'debut', 'secondes')} for c, _ in ETAPES}},
                      'avancement': avancement, 'photos': photos, 'rendus': rendus})
    return {'maintenant': _maintenant(), 'typiques': DUREES_TYPIQUES, 'angles': [{'cle': c, 'titre': t} for c, t in ANGLES], 'depots': liste}


TAILLES_VIGNETTE = {'petite': 320, 'grande': 1600}  # mosaïque ; visionneuse


def vignette(did, rang, taille='petite'):
    """Une des photos tirées des vidéos, réduite (sips, sur le Mac) et gardée dans vignettes/ : 320 px pour la mosaïque,
    1600 px pour la visionneuse."""
    if taille not in TAILLES_VIGNETTE:
        raise ValueError('Taille inconnue.')
    depot3d.lire(did)
    dossier = depot3d.DOSSIER / did
    photos = _photos(dossier)
    if not 0 <= rang < VIGNETTES or len(photos) < VIGNETTES:
        raise ValueError('Vignette absente.')
    nom = photos[rang * len(photos) // VIGNETTES]  # réparties sur les trois tours
    cible = dossier / 'vignettes' / (Path(nom).stem + ('' if taille == 'petite' else '-' + taille) + '.jpg')
    if not cible.is_file():
        cible.parent.mkdir(exist_ok=True)
        subprocess.run(['sips', '-Z', str(TAILLES_VIGNETTE[taille]), '-s', 'format', 'jpeg', str(dossier / 'photos' / nom), '--out', str(cible)],
                       capture_output=True, timeout=30, check=True)
    return cible


def _noter_angle(did, ambiance, angle, etat, erreur=None):
    def changer(depot):
        depot.setdefault('angles', {})[nom_rendu(ambiance, angle)] = {'etat': etat, 'le': _maintenant(), **({'erreur': erreur} if erreur else {})}
    return depot3d.modifier(did, changer)


def demander_angle(did, ambiance, angle):
    """Un autre cadrage d'un rendu, calculé à la suite dans la file (≈ 1 min) ; sans effet s'il existe ou est demandé."""
    if ambiance not in AMBIANCES or angle not in dict(ANGLES):
        raise ValueError('Décor ou angle inconnu.')
    depot = depot3d.lire(did)
    if (depot.get('chaine') or {}).get('etat') != 'fini':
        raise ValueError('Le modèle 3D de ce dépôt n’est pas encore terminé.')
    nom = nom_rendu(ambiance, angle)
    if (depot3d.DOSSIER / did / 'rendus' / nom).is_file():
        return 'fini'
    with _VERROU:
        if (depot.get('angles') or {}).get(nom, {}).get('etat') in ('attente', 'en_cours') and (did, nom) in _ANGLES_DEMANDES:
            return 'attente'
        _ANGLES_DEMANDES.add((did, nom))
        _noter_angle(did, ambiance, angle, 'attente')
        _FILE.put(('angle', did, ambiance, angle))
        if not _TRAVAILLEUR or not _TRAVAILLEUR[0].is_alive():
            _TRAVAILLEUR[:] = [threading.Thread(target=_travailler, daemon=True, name='chaine3d')]
            _TRAVAILLEUR[0].start()
    return 'attente'


_ANGLES_DEMANDES = set()


def rendre_angle(did, ambiance, angle, executer=subprocess.run):
    """Rend un cadrage avec mise_en_scene_lbt.py ; validé, le plateau reçoit aussi ce rendu dans Scans 3D/modeles/."""
    nom = nom_rendu(ambiance, angle)
    try:
        depot = depot3d.lire(did)
        dossier = depot3d.DOSSIER / did
        _noter_angle(did, ambiance, angle, 'en_cours')
        (dossier / 'rendus').mkdir(exist_ok=True)
        cmd = [BLENDER, '--background', '--python', str(OUTILS / 'mise_en_scene_lbt.py'), '--', str(dossier / 'modele.usdz'),
               str(dossier / 'rendus' / nom), ambiance, str(depot.get('longueur_cm') or 38), '0', angle]
        with open(dossier / 'chaine.log', 'a') as f:
            f.write(f'\n== angle {nom} {_maintenant()} : {" ".join(cmd)}\n');f.flush()
            try:
                code = executer(cmd, stdout=f, stderr=subprocess.STDOUT, timeout=DUREE_MAX['rendus'], cwd=str(dossier),
                                env={**os.environ, 'SCAN3D_BIBLIOTHEQUE': str(chemins.SCANS3D / 'bibliotheque')}).returncode
            except subprocess.TimeoutExpired:
                code = 'délai dépassé'
        if code != 0 or not (dossier / 'rendus' / nom).is_file():
            return _noter_angle(did, ambiance, angle, 'echec', f'Rendu {nom} : {code if code else "fichier absent"}. ' + fin_journal(dossier / 'chaine.log', 3))
        valide = MODELES / depot['plateau']
        try:
            if json.loads((valide / 'version.json').read_text()).get('depot') == did:
                shutil.copy2(dossier / 'rendus' / nom, valide / nom)
        except (OSError, ValueError):
            pass
        return _noter_angle(did, ambiance, angle, 'fini')
    finally:
        with _VERROU:
            _ANGLES_DEMANDES.discard((did, nom))
