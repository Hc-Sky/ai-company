#!/usr/bin/env python3
"""Rattrapage des images des articles de l'ERP (coordination/images_erp.py), à la main.

    .runtime/rag-venv/bin/python ops/images-erp.py

Lit l'ERP une fois (lecture seule) et génère les images qui manquent, dans les plafonds. D'ordinaire, rien à lancer :
l'ERP appelle `POST /api/images-erp` à chaque article créé (docs/IMAGES_ERP.md). Même effet que le bouton « Rattraper les
articles sans image » de la page /images-erp. Sans `.env.images` complet, ne génère rien.
"""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from coordination import images_erp  # noqa: E402

if __name__ == '__main__':
    print(json.dumps(images_erp.passage(origine='commande'), ensure_ascii=False), flush=True)
