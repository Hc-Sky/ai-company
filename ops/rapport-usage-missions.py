"""Rapport en lecture seule : aucune exécution d’agent, aucun quota inventé."""
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from coordination.usage import markdown

def main():
    for path in sorted((ROOT/'.runtime/missions/jobs').glob('*.json')):
        print(markdown(json.loads(path.read_text()))+'\n\n')

if __name__=='__main__':main()
