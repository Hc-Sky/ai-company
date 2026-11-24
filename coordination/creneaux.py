"""Créneaux de production, repris de noctua (noyau/creneaux.py) : les tâches gourmandes tournent la nuit, sans entamer
la matinée de l'utilisateur.

L'abonnement Codex compte l'usage par fenêtres de 5 heures, ouvertes au premier appel. Un appel de l'agence à 4 h
ouvrirait une fenêtre jusqu'à 9 h : la matinée serait entamée. D'où la règle de la nuit (de NUIT_DEBUT à LIBRE_MAX) :
un appel n'est permis que si la fenêtre qui le contient se termine avant LIBRE (8 h) pour une nouvelle production,
avant LIBRE_MAX (9 h, retard toléré) pour la suite d'une chaîne déjà commencée. La fin de la fenêtre en cours est
connue par le suivi du quota (`quota_codex`) ; sans fenêtre ouverte, un appel en ouvre une de 5 heures.

Créneau de chaque étape :
- `jour` : peut tourner à tout moment (de nuit, sous la règle de la fenêtre) ;
- `nuit` : production qui peut attendre la nuit ;
- `nuit_suite` : suite d'une chaîne commencée (relecture, correction).
Une étape de nuit qui ne pourrait plus attendre la nuit suivante sans manquer son échéance passe en journée.

Quota : de jour, l'agence s'arrête à SEUIL % d'une fenêtre ; la nuit, la fenêtre de 5 heures peut être utilisée
entièrement (elle se termine avant le réveil), le seuil de la semaine s'applique toujours.
"""
from datetime import datetime, time, timedelta
import json
import os
from pathlib import Path
from zoneinfo import ZoneInfo

PARIS = ZoneInfo('Europe/Paris')
CRENEAUX = ('jour', 'nuit', 'nuit_suite')
NUIT_DEBUT, LIBRE, LIBRE_MAX = time(0, 0), time(8, 0), time(9, 0)
DUREE_FENETRE = timedelta(hours=5)
MARGE_AVANT_FIN = timedelta(minutes=40)  # temps laissé à une étape lancée la nuit pour finir avant la fin de sa fenêtre
MARGE_VALIDATION = timedelta(hours=2)  # temps laissé à l'utilisateur pour valider avant l'échéance
SEUIL = 90  # % d'une fenêtre, de jour ; la nuit : 100 % pour la fenêtre de 5 heures


def _local(maintenant):
    return maintenant.astimezone(PARIS)


def periode_nuit(maintenant):
    return NUIT_DEBUT <= _local(maintenant).time() < LIBRE_MAX


def _matin(maintenant, heure):
    """Heure `heure` du matin qui termine la nuit en cours (ou la prochaine)."""
    local = _local(maintenant)
    jour = local.date() if local.time() < LIBRE_MAX else local.date() + timedelta(days=1)
    return datetime.combine(jour, heure, PARIS)


def fin_fenetre(maintenant, quota):
    """Fin de la fenêtre de 5 heures qui contiendra un appel fait maintenant."""
    reprise = ((quota or {}).get('fenetres') or {}).get('cinq_heures', {}).get('reprise')
    if isinstance(reprise, (int, float)):
        fin = datetime.fromtimestamp(reprise, PARIS)
        if fin > maintenant:
            return fin
    return maintenant + DUREE_FENETRE


# « Travailler maintenant » : l'agence fait en journée le travail de nuit jusqu'à l'heure donnée (Mac éteint la nuit).
# ATELIER_TRAVAIL_FORCE : autre fichier (les tests l'utilisent pour ne jamais lire le vrai réglage).
FORCE = Path(os.environ.get('ATELIER_TRAVAIL_FORCE') or Path(__file__).resolve().parents[1] / '.runtime/agence-seo/travailler-maintenant.json')


def travailler_maintenant(jusqu_a, fichier=None):
    """Autorise le travail de nuit en journée jusqu'à `jusqu_a` (datetime) ; None l'arrête."""
    f = Path(fichier or FORCE)
    if jusqu_a is None:
        f.unlink(missing_ok=True);return None
    f.parent.mkdir(parents=True, exist_ok=True);f.write_text(json.dumps({'jusqu_a': jusqu_a.isoformat()}))
    return jusqu_a


def travail_force(maintenant, fichier=None):
    """L'heure jusqu'à laquelle l'agence travaille maintenant, ou None."""
    try:
        fin = datetime.fromisoformat(json.loads(Path(fichier or FORCE).read_text())['jusqu_a'])
    except (OSError, ValueError, KeyError):
        return None
    return fin if maintenant < fin else None


def autorises(maintenant, quota=None):
    """Créneaux des étapes qui peuvent être lancées maintenant (aucun : l'agence attend)."""
    if not periode_nuit(maintenant):
        fin = travail_force(maintenant)
        return CRENEAUX if fin and maintenant + MARGE_AVANT_FIN / 4 < fin else ('jour',)
    fin = fin_fenetre(maintenant, quota)
    if maintenant + MARGE_AVANT_FIN > fin:
        return ()
    if fin <= _matin(maintenant, LIBRE):
        return CRENEAUX
    if fin <= _matin(maintenant, LIBRE_MAX):
        return ('jour', 'nuit_suite')
    return ()


def pret_le(maintenant, quota=None):
    """Heure à laquelle un travail confié maintenant à la nuit sera prêt à valider."""
    if periode_nuit(maintenant) and 'nuit' in autorises(maintenant, quota):
        return _matin(maintenant, LIBRE)
    local = _local(maintenant)
    debut = datetime.combine(local.date(), NUIT_DEBUT, PARIS)
    if debut <= local:
        debut += timedelta(days=1)
    return _matin(debut, LIBRE)


def decider(echeance, maintenant, quota=None):
    """« nuit » si le travail peut être fait la nuit et validé à temps, sinon « jour » (tout de suite)."""
    return 'nuit' if pret_le(maintenant, quota) + MARGE_VALIDATION <= echeance else 'jour'


def peut_lancer(creneau, echeance, maintenant, quota=None):
    """L'étape peut-elle partir maintenant ? Une étape de nuit qui ne peut plus attendre passe en journée."""
    if creneau != 'jour' and echeance and decider(echeance, maintenant, quota) == 'jour':
        creneau = 'jour'
    return creneau in autorises(maintenant, quota)


def quota_atteint(maintenant, quota):
    """La nuit, la fenêtre de 5 heures peut être utilisée entièrement ; la semaine garde son seuil."""
    seuils = {'cinq_heures': 100 if periode_nuit(maintenant) else SEUIL, 'semaine': SEUIL}
    return any((f.get('pct') or 0) >= seuils.get(nom, SEUIL) for nom, f in ((quota or {}).get('fenetres') or {}).items())


def prochaine_nuit(maintenant):
    """Début de la prochaine période de nuit (ou maintenant, si on y est)."""
    if periode_nuit(maintenant):
        return maintenant
    local = _local(maintenant)
    return datetime.combine(local.date() + timedelta(days=1), NUIT_DEBUT, PARIS)
