"""Limites de l'abonnement Codex qui fait tourner les agents : fenêtre de 5 heures et fenêtre de la semaine.

Lecture auprès du serveur d'application de Codex (`codex app-server`, requête `account/rateLimits/read`) : aucun
modèle n'est appelé, aucun token consommé. Le battement /tick relance une mesure en arrière-plan toutes les
5 minutes ; les pages lisent seulement le cache, sans jamais lancer Codex. Comme dans noctua, une fenêtre dont l'heure de remise à zéro est
passée repart à 0 en attendant la mesure suivante.
"""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import queue
import subprocess
import threading
import time

from coordination.isolation import CODEX, ROOT, clean_environment

CACHE = ROOT / '.runtime/quota-codex.json'
FRAICHEUR = 300  # secondes entre deux mesures
DELAI = 20  # secondes au plus pour une mesure
FENETRES = {300: 'cinq_heures', 10080: 'semaine'}
_verrou = threading.Lock()


def interpreter(reponse):
    """Réponse de `account/rateLimits/read` → fenêtres en pourcentage, sans les identifiants des crédits."""
    limites = (reponse or {}).get('rateLimits') or {}
    fenetres = {}
    for cote in ('primary', 'secondary'):
        f = limites.get(cote) or {}
        nom = FENETRES.get(f.get('windowDurationMins'))
        if nom and isinstance(f.get('usedPercent'), (int, float)):
            fenetres[nom] = {'pct': round(f['usedPercent']), 'reprise': f.get('resetsAt')}
    remises = ((reponse or {}).get('rateLimitResetCredits') or {}).get('availableCount')
    return {'formule': limites.get('planType'), 'fenetres': fenetres, 'atteinte': limites.get('rateLimitReachedType'),
            'remises_disponibles': remises if isinstance(remises, int) else None}


def mesurer(commande=None, delai=DELAI):
    """Un échange court avec le serveur d'application de Codex ; le processus est toujours arrêté à la fin."""
    proc = subprocess.Popen(commande or [str(CODEX), 'app-server'], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, text=True, cwd=str(ROOT), env=clean_environment(os.environ))
    fin = time.monotonic() + delai
    lignes = queue.Queue()

    def lire():
        # Fil de lecture dédié : deux lignes arrivées ensemble ne restent jamais coincées dans un tampon.
        with proc.stdout:
            for ligne in proc.stdout:
                lignes.put(ligne)
        lignes.put(None)
    threading.Thread(target=lire, daemon=True).start()

    def envoyer(message):
        proc.stdin.write(json.dumps(message) + '\n');proc.stdin.flush()

    def attendre(ident):
        while (reste := fin - time.monotonic()) > 0:
            try:
                ligne = lignes.get(timeout=reste)
            except queue.Empty:
                break
            if ligne is None:
                break
            try:
                message = json.loads(ligne)
            except ValueError:
                continue
            if isinstance(message, dict) and message.get('id') == ident:
                if 'error' in message:
                    raise RuntimeError(str((message['error'] or {}).get('message') or 'erreur Codex')[:200])
                return message.get('result')
        raise TimeoutError('Codex n’a pas répondu à temps')
    try:
        envoyer({'id': 1, 'method': 'initialize', 'params': {'clientInfo': {'name': 'atelier', 'title': "L'Atelier", 'version': '1'}}})
        attendre(1)
        envoyer({'method': 'initialized'})
        envoyer({'id': 2, 'method': 'account/rateLimits/read'})
        return interpreter(attendre(2))
    finally:
        proc.kill();proc.wait(timeout=5)
        for flux in (proc.stdin,):
            try:
                flux.close()
            except OSError:
                pass


def _lire(cache):
    try:
        return json.loads(Path(cache).read_text())
    except (OSError, ValueError):
        return {}


def actualiser(cache=CACHE, mesure=mesurer):
    """Nouvelle mesure ; en cas d'échec, la précédente reste affichée avec l'erreur."""
    if not _verrou.acquire(blocking=False):
        return _lire(cache)
    try:
        maintenant = datetime.now(timezone.utc).isoformat(timespec='seconds')
        try:
            etat = {**mesure(), 'mesure_le': maintenant, 'erreur': None}
        except (OSError, RuntimeError, TimeoutError, ValueError, subprocess.SubprocessError) as exc:
            etat = {**_lire(cache), 'essai_le': maintenant, 'erreur': str(exc)[:200] or exc.__class__.__name__}
        Path(cache).parent.mkdir(parents=True, exist_ok=True)
        provisoire = Path(cache).with_suffix('.tmp');provisoire.write_text(json.dumps(etat));provisoire.replace(cache)
        return etat
    finally:
        _verrou.release()


def _age(etat, instant):
    derniere = etat.get('essai_le') or etat.get('mesure_le')
    return instant - datetime.fromisoformat(derniere).timestamp() if derniere else None


def planifier(cache=CACHE, maintenant=None, lancer=None):
    """Appelé par le battement /tick (chaque minute) : une mesure en arrière-plan si la dernière a plus de 5 minutes."""
    age = _age(_lire(cache), maintenant or time.time())
    if age is not None and age <= FRAICHEUR:
        return False
    (lancer or (lambda: threading.Thread(target=actualiser, args=(cache,), daemon=True).start()))()
    return True


def actuel(cache=CACHE, maintenant=None):
    """Pour la barre latérale : dernière mesure connue, fenêtres échues remises à 0. Simple lecture, jamais de processus."""
    etat = _lire(cache)
    instant = maintenant or time.time()
    fenetres = {}
    for nom, f in (etat.get('fenetres') or {}).items():
        echue = isinstance(f.get('reprise'), (int, float)) and f['reprise'] <= instant
        fenetres[nom] = {'pct': 0 if echue else f.get('pct'), 'reprise': None if echue else f.get('reprise')}
    return {'formule': etat.get('formule'), 'fenetres': fenetres, 'mesure_le': etat.get('mesure_le'), 'erreur': etat.get('erreur'),
            'atteinte': etat.get('atteinte'), 'remises_disponibles': etat.get('remises_disponibles')}
