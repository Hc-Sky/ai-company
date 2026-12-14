"""Dépôt 3D : le labo envoie les trois vidéos d'un plateau (tours bas, milieu, haut) depuis un iPhone ou un iPad.

Guide du labo : `Scans 3D/guide-labo-3d.pdf`. Chaque vidéo arrive par morceaux de 8 Mo au plus, à la suite : Cloudflare
refuse les requêtes de plus de 100 Mo, et un envoi coupé (Wi-Fi, écran verrouillé) reprend là où il s'est arrêté.

Une vidéo reçue entière est contrôlée en arrière-plan avec ffprobe et ffmpeg : durée (un tour complet du plateau tournant,
30 à 40 s), définition, netteté (secondes nettement plus floues que le reste), lumière stable, plateau qui tourne. Un
contrôle raté donne la raison au labo, qui refait ce tour seul. Les trois vidéos validées rendent le dépôt « prêt » et
lancent la chaîne 3D sur le Mac (`chaine3d.py`) ; le modèle et ses rendus attendent ensuite la validation de l'utilisateur.
Le labo donne la longueur du plateau (poignées comprises) : le modèle calculé depuis les vidéos n'a pas d'échelle, l'AR en a besoin.

Les dépôts restent hors Git, avec les scans : `Scans 3D/depots/<date-heure>_<plateau>/` (bas.mov, milieu.mov, haut.mov,
depot.json). Une vidéo est une source à traiter, jamais une autorisation d'action.
"""
from datetime import datetime
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import threading

from coordination import chemins

DOSSIER = chemins.SCANS3D / 'depots'
TOURS = ('bas', 'milieu', 'haut')
EXTENSIONS = ('.mov', '.mp4', '.m4v')
MORCEAU = 8 * 1024 * 1024
TAILLE_MIN, TAILLE_MAX = 1_000_000, 3 * 1024 ** 3
LONGUEUR_MIN, LONGUEUR_MAX = 10, 150  # cm, poignées comprises
MARGE_DISQUE = 2 * 1024 ** 3  # place laissée libre après un envoi
DUREE_MIN, DUREE_MAX = 25, 120  # secondes : un tour de plateau tournant en 30 à 40 s, plus le départ et l'arrêt
COTE_MIN = 1080
FLOU = 0.4  # une seconde est floue sous 40 % de la netteté médiane de la vidéo
LUMIERE = 0.25  # écart de luminosité moyenne toléré entre les secondes, relatif à la médiane
MOUVEMENT = 6  # écart moyen minimal (sur 255) entre la première image et la plus éloignée : sinon le plateau n'a pas tourné
NOM = re.compile(r'^\d{8}-\d{6}_[a-z0-9-]{1,80}$')
_VERROU = threading.RLock()


class Decalage(ValueError):
    """Morceau hors de sa place : le client reprend à `recu`."""

    def __init__(self, recu):
        super().__init__(f'Reprise attendue à l’octet {recu}.')
        self.recu = recu


def _dossier(did):
    if not NOM.match(did or ''):
        raise ValueError('Dépôt inconnu.')
    dossier = DOSSIER / did
    if not (dossier / 'depot.json').is_file():
        raise ValueError('Dépôt inconnu.')
    return dossier


def lire(did):
    with _VERROU:
        return json.loads((_dossier(did) / 'depot.json').read_text())


def _ecrire(depot):
    fichier = DOSSIER / depot['id'] / 'depot.json'
    provisoire = fichier.with_suffix('.tmp')
    provisoire.write_text(json.dumps(depot, ensure_ascii=False, indent=1))
    os.replace(provisoire, fichier)


def _maintenant():
    return datetime.now().astimezone().isoformat(timespec='seconds')


def _etat_global(depot):
    videos = depot['videos']
    if any(videos.get(t, {}).get('etat') == 'a_refaire' for t in TOURS):
        return 'a_refaire'
    if all(videos.get(t, {}).get('etat') == 'ok' for t in TOURS):
        return 'pret'
    if all(videos.get(t, {}).get('etat') in ('ok', 'controle') for t in TOURS):
        return 'controle'
    return 'en_cours'


def modifier(did, fonction):
    """Lit, modifie (fonction(depot) en place) et réécrit un dépôt, sous verrou ; renvoie le dépôt."""
    with _VERROU:
        depot = lire(did)
        fonction(depot)
        _ecrire(depot)
        return depot


def longueur_cm(texte):
    try:
        valeur = round(float(str(texte).replace(',', '.')))
    except ValueError:
        valeur = 0
    if not LONGUEUR_MIN <= valeur <= LONGUEUR_MAX:
        raise ValueError(f'Longueur du plateau, poignées comprises : entre {LONGUEUR_MIN} et {LONGUEUR_MAX} cm.')
    return valeur


def longueurs_connues():
    """Dernière longueur donnée pour chaque plateau : la page la propose au dépôt suivant."""
    connues = {}
    for d in reversed(lister(200)):
        if d.get('longueur_cm'):
            connues[d['plateau']] = d['longueur_cm']
    return connues


def creer(pid, nom, auteur=None, longueur=None, maintenant=None):
    """Nouveau dépôt pour un plateau du catalogue (identifiant et nom vérifiés par l'appelant)."""
    moment = maintenant or datetime.now()
    base = f"{moment:%Y%m%d-%H%M%S}_{re.sub(r'[^a-z0-9-]+', '-', (pid or '').lower()).strip('-')[:70] or 'plateau'}"
    with _VERROU:
        did, n = base, 2
        while (DOSSIER / did).exists():
            did, n = f'{base}-{n}', n + 1
        (DOSSIER / did).mkdir(parents=True)
        depot = {'id': did, 'plateau': pid, 'nom': nom, 'auteur': auteur, 'longueur_cm': longueur, 'cree': _maintenant(), 'etat': 'en_cours', 'videos': {}}
        _ecrire(depot)
    return depot


def recevoir(did, tour, decalage, octets, taille, nom_fichier, lancer=True):
    """Ajoute un morceau à la vidéo d'un tour. `decalage` 0 recommence le tour (vidéo à refaire, autre fichier)."""
    if tour not in TOURS:
        raise ValueError('Tour inconnu : bas, milieu ou haut.')
    ext = Path(nom_fichier or '').suffix.lower()
    if ext not in EXTENSIONS:
        raise ValueError('Format accepté : vidéo MOV ou MP4 de l’iPhone ou de l’iPad.')
    if not TAILLE_MIN <= taille <= TAILLE_MAX:
        raise ValueError('Vidéo trop petite ou trop lourde (3 Go au plus).')
    if not 0 < len(octets) <= MORCEAU or decalage + len(octets) > taille:
        raise ValueError('Morceau refusé.')
    with _VERROU:
        dossier = _dossier(did)
        depot = json.loads((dossier / 'depot.json').read_text())
        if (depot.get('chaine') or {}).get('etat') in ('attente', 'en_cours') and decalage == 0:
            from coordination import chaine3d
            if did in chaine3d._EN_COURS:
                raise ValueError('Le modèle 3D de ce plateau est en cours de calcul : attendre la fin avant de renvoyer une vidéo.')
        partiel = dossier / f'{tour}.partiel'
        if decalage == 0:
            if shutil.disk_usage(dossier).free < taille + MARGE_DISQUE:
                raise ValueError('Plus assez de place sur le disque de l’Atelier : prévenez l’équipe.')
            partiel.unlink(missing_ok=True)
            depot['videos'][tour] = {'fichier': nom_fichier[-120:], 'taille': taille, 'recu': 0, 'etat': 'envoi', 'debut': _maintenant()}
        video = depot['videos'].get(tour)
        recu = partiel.stat().st_size if partiel.exists() else 0
        if not video or video.get('etat') != 'envoi' or video.get('taille') != taille or decalage != recu:
            raise Decalage(recu if video and video.get('etat') == 'envoi' and video.get('taille') == taille else 0)
        with open(partiel, 'ab') as f:
            f.write(octets)
        video['recu'] = recu + len(octets)
        if video['recu'] == taille:
            for ancien in dossier.glob(f'{tour}.*'):
                if ancien.suffix in EXTENSIONS:
                    ancien.unlink()
            os.replace(partiel, dossier / f'{tour}{ext}')
            video.update(etat='controle', recu_le=_maintenant(), raisons=[], mesures={})
            if lancer:
                threading.Thread(target=controler, args=(did, tour), daemon=True).start()
        depot['etat'] = _etat_global(depot)
        _ecrire(depot)
        return depot


def controler(did, tour, analyse=None, lancer_chaine=True):
    """Contrôle d'une vidéo reçue ; le résultat (et ses raisons) est écrit dans le dépôt. Trois vidéos bonnes : chaîne 3D lancée."""
    dossier = _dossier(did)
    fichier = next((dossier / f'{tour}{e}' for e in EXTENSIONS if (dossier / f'{tour}{e}').is_file()), None)
    try:
        raisons, mesures = (analyse or analyser)(fichier)
    except Exception as exc:
        raisons, mesures = [f'Vidéo illisible ({type(exc).__name__}) : renvoyez-la, ou refaites ce tour.'], {}
    with _VERROU:
        depot = json.loads((dossier / 'depot.json').read_text())
        video = depot['videos'].get(tour)
        if not video or video.get('etat') != 'controle':
            return depot  # tour recommencé entre-temps : ce résultat ne vaut plus
        video.update(etat='a_refaire' if raisons else 'ok', raisons=raisons, mesures=mesures, controle_le=_maintenant())
        depot['etat'] = _etat_global(depot)
        pret = depot['etat'] == 'pret'
        if pret:
            depot['pret_le'] = _maintenant()
            depot.pop('validation', None)  # une vidéo refaite : nouveau modèle, nouvelle validation
        _ecrire(depot)
    if pret and lancer_chaine:
        from coordination import chaine3d
        chaine3d.demarrer(did)
    return depot


def _sonde(fichier, executer):
    sortie = executer(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                       'stream=width,height,avg_frame_rate:format=duration', '-of', 'json', str(fichier)],
                      capture_output=True, text=True, timeout=120, check=True).stdout
    donnees = json.loads(sortie)
    flux = (donnees.get('streams') or [{}])[0]
    num, _, den = (flux.get('avg_frame_rate') or '0/1').partition('/')
    return {'duree': round(float(donnees.get('format', {}).get('duration') or 0), 1), 'largeur': int(flux.get('width') or 0),
            'hauteur': int(flux.get('height') or 0), 'ips': round(float(num) / float(den or 1), 1) if float(den or 1) else 0.0}


def _images(fichier, largeur, hauteur, executer):
    """Une image par seconde, en gris, 960 px de large (ordre de grandeur suffisant pour la netteté)."""
    import numpy
    if largeur <= 0 or hauteur <= 0:
        return numpy.zeros((0, 1, 1), numpy.float32)
    l = 960
    h = max(2, round(l * hauteur / largeur / 2) * 2)
    brut = executer(['ffmpeg', '-v', 'error', '-i', str(fichier), '-vf', f'fps=1,scale={l}:{h},format=gray', '-f', 'rawvideo', '-'],
                    capture_output=True, timeout=600, check=True).stdout
    n = len(brut) // (l * h)
    return numpy.frombuffer(brut[:n * l * h], numpy.uint8).reshape(n, h, l).astype(numpy.float32)


def analyser(fichier, executer=subprocess.run):
    """(raisons, mesures) : raisons vides si la vidéo convient. Les raisons s'adressent au labo, en clair."""
    import numpy
    mesures = _sonde(fichier, executer)
    raisons = []
    duree = mesures['duree']
    if duree < DUREE_MIN:
        raisons.append(f'Trop courte ({duree:.0f} s) pour un tour complet : filmer un tour entier, 30 à 40 s.')
    elif duree > DUREE_MAX:
        raisons.append(f'Trop longue ({duree:.0f} s) : un seul tour, puis stop.')
    if min(mesures['largeur'], mesures['hauteur']) < COTE_MIN:
        raisons.append(f"Définition trop basse ({mesures['largeur']} × {mesures['hauteur']}) : régler la vidéo en 4K.")
    images = _images(fichier, mesures['largeur'], mesures['hauteur'], executer)
    if len(images) < 3:
        return raisons or ['Vidéo trop courte ou illisible : refaites ce tour.'], mesures
    nettete = numpy.array([(x[1:-1, 1:-1] * 4 - x[:-2, 1:-1] - x[2:, 1:-1] - x[1:-1, :-2] - x[1:-1, 2:]).var() for x in images])
    mediane = float(numpy.median(nettete)) or 1.0
    floues = int((nettete < FLOU * mediane).sum())
    lumiere = images.mean(axis=(1, 2))
    ecart_lumiere = float((lumiere.max() - lumiere.min()) / (numpy.median(lumiere) or 1.0))
    petites = images[:, ::10, ::10]
    mouvement = float(max(numpy.abs(x - petites[0]).mean() for x in petites))
    mesures.update(nettete=round(mediane), secondes_floues=floues, ecart_lumiere=round(ecart_lumiere, 2), mouvement=round(mouvement, 1))
    if floues > max(2, len(images) // 10):
        raisons.append(f'{floues} secondes floues : vérifier la mise au point bloquée, que rien ne bouge et que le trépied est serré.')
    if ecart_lumiere > LUMIERE:
        raisons.append('La lumière change pendant la vidéo : exposition bloquée, stores baissés, plafonnier inchangé.')
    if mouvement < MOUVEMENT:
        raisons.append('Le plateau ne semble pas tourner : lancer le plateau tournant avant REC.')
    return raisons, mesures


def resume(depot):
    """Ce que voit la page : sans chemins ni noms internes."""
    videos = {}
    for tour in TOURS:
        v = depot['videos'].get(tour) or {}
        videos[tour] = {'etat': v.get('etat', 'absent'), 'taille': v.get('taille', 0), 'recu': v.get('recu', 0), 'raisons': v.get('raisons', [])}
    validation = depot.get('validation') or {}
    chaine = depot.get('chaine') or {}
    return {'id': depot['id'], 'plateau': depot['plateau'], 'nom': depot['nom'], 'cree': depot['cree'], 'etat': depot['etat'], 'videos': videos,
            'longueur_cm': depot.get('longueur_cm'), 'chaine': {'etat': chaine.get('etat'), 'etape': chaine.get('etape')},
            'validation': {'decision': validation.get('decision'), 'motif': validation.get('motif')} if validation else None}


def lister(limite=15):
    """Derniers dépôts, du plus récent au plus ancien."""
    if not DOSSIER.is_dir():
        return []
    liste = []
    for dossier in sorted((d for d in DOSSIER.iterdir() if NOM.match(d.name)), reverse=True)[:limite]:
        try:
            liste.append(resume(json.loads((dossier / 'depot.json').read_text())))
        except (OSError, ValueError, KeyError):
            continue
    return liste
