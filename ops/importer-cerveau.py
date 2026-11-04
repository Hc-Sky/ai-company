"""Importe le dossier de données de La Belle Table dans la couche brute du cerveau SEO, reconstruit le référentiel, puis affiche le bilan.

Usage : .runtime/rag-venv/bin/python ops/importer-cerveau.py [dossier]   (par défaut ~/Documents/LBT-donnees)
Lecture seule sur le dossier source ; aucune donnée envoyée ; aucun modèle appelé.
"""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from coordination import cerveau, recherche, referentiel

dossier = Path(sys.argv[1] if len(sys.argv) > 1 else Path.home() / 'Documents/LBT-donnees')
bilan = cerveau.importer_dossier(dossier)
etat = cerveau.resume()
print(json.dumps({'lot': bilan['lot'], 'nouveaux': sum(f['etat'] == 'importé' for f in bilan['fichiers']), 'deja': sum(f['etat'] != 'importé' for f in bilan['fichiers']),
                  'depots': bilan['depots'], 'total': {k: etat[k] for k in ['fichiers', 'par_genre', 'lignes', 'documents', 'ecarts']}}, ensure_ascii=False, indent=1))
print(json.dumps({'referentiel': referentiel.construire(), 'fiches': recherche.construire_fiches()}, ensure_ascii=False, indent=1))
modele = recherche.modele_actif()
if modele:
    print(json.dumps({'index': recherche.indexer(modele)}, ensure_ascii=False))
