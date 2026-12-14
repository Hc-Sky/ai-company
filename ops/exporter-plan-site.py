"""Exporte le plan du nouveau site (pages, maillage, redirections, gabarits, règles) depuis le cerveau SEO, sans modèle.

Le site Astro (dépôt la-belle-table-site) lit ce fichier pour générer ses pages ; il se régénère après chaque décision.
Usage : .runtime/rag-venv/bin/python ops/exporter-plan-site.py [--sortie <dépôt du site>/seo/plan.json]   (par défaut coordination/chemins.py : SITE)
"""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from coordination import plan_site


def main():
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0]);a.add_argument('--sortie', type=Path, default=plan_site.SORTIE)
    print(json.dumps(plan_site.ecrire(a.parse_args().sortie), ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
