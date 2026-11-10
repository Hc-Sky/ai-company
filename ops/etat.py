"""L'état du projet en un écran, sans modèle et sans rien modifier : ./atelier etat (--json pour le détail)."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from coordination import etat

e = etat.etat()
print(json.dumps(e, ensure_ascii=False, indent=1, default=str) if '--json' in sys.argv else etat.texte(e))
