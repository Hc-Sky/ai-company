"""Emplacements des dossiers de La Belle Table hors du projet : dépôt du site, données réelles, coffre Obsidian, scans 3D.

Ils sont regroupés ici pour être déplacés d'un seul geste. Par défaut ils se trouvent sous
`~/Documents/Travail/La Belle Table`. Sur un autre poste ou sur le serveur, la variable d'environnement
`ATELIER_LBT` désigne ce dossier parent. Le dépôt de l'Atelier n'a pas besoin de réglage : chaque module
le situe à partir de son propre fichier.
"""
import os
from pathlib import Path

MAISON = Path.home()
LBT = Path(os.environ.get('ATELIER_LBT') or MAISON / 'Documents/Travail/La Belle Table').expanduser()
SITE = LBT / 'la-belle-table-site'
DONNEES = LBT / 'LBT-donnees'
OBSIDIAN = LBT / 'LBT-cerveau-obsidian'
SCANS3D = LBT / 'Scans 3D'  # scans, modèles et dépôts du labo (Dépôt 3D)


def relatif_maison(chemin):
    """Chemin relatif au dossier personnel (format des sauvegardes) ; un dossier situé ailleurs garde son chemin entier, sans le / initial."""
    chemin = Path(chemin)
    try:
        return str(chemin.relative_to(MAISON))
    except ValueError:
        return str(chemin).lstrip('/')
