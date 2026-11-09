"""Exporte le plan du nouveau site (pages, maillage, redirections, gabarits, règles) depuis le cerveau SEO, sans modèle.

Le site Astro (dépôt la-belle-table-site) lit ce fichier pour générer ses pages ; il se régénère après chaque décision.
Usage : .runtime/rag-venv/bin/python ops/exporter-plan-site.py [--sortie ~/Documents/la-belle-table-site/seo/plan.json]
"""
import argparse
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from coordination import plan_site

SORTIE = Path.home() / 'Documents/la-belle-table-site/seo/plan.json'


def main():
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0]);a.add_argument('--sortie', type=Path, default=SORTIE)
    sortie = a.parse_args().sortie.expanduser()
    plan = plan_site.export()
    sortie.parent.mkdir(parents=True, exist_ok=True)
    provisoire = sortie.with_suffix('.json.tmp')
    provisoire.write_text(json.dumps(plan, ensure_ascii=False, indent=1) + '\n');os.replace(provisoire, sortie)
    print(json.dumps({'fichier': str(sortie), **plan_site.resume(plan)}, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
