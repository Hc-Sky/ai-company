# Scans 3D des plateaux

Outils de la chaîne photo → modèle 3D (projet du 24 novembre 2026). Consignes de prise de vue et principes : documents
« Cahier des charges — prise de vue 3D des plateaux » et « Plateaux en 3D — comment ça marche » (Claude Docs).

Les photos et les modèles restent hors Git, dans `~/Documents/Scans 3D/<date>_<objet>_<n°>/`.

| Outil | Usage |
| --- | --- |
| `reconstruire.swift` | `swift scan3d/reconstruire.swift <photos> <modele.usdz \| dossier OBJ> [--detail medium] [--sans-masque] [--ordre libre]` : Object Capture d'Apple, sur le Mac, sans envoi en ligne. `medium` pour le web, `full`/`raw` pour les rendus. |
| `disque-gradue.swift` | `swift scan3d/disque-gradue.swift <sortie.pdf>` : disque A4 (24 repères à 15°, 36 à 10°) qui remplace le plateau tournant pour un essai. Imprimer à 100 %. |
| `essai_synthetique.py` | `blender --background --python scan3d/essai_synthetique.py -- <dossier>` : 82 photos d'un objet virtuel selon le protocole, pour éprouver la chaîne sans vraies photos. |

Prérequis : Mac Apple Silicon (Object Capture pris en charge, vérifié sur le M5), Blender (`brew install --cask blender`,
5.3 installé le 24 novembre). Capture guidée : iPhone 14 Pro (LiDAR) avec Reality Composer ; les iPad non Pro font des photos à la main.

Essai du 24 novembre : 82 photos virtuelles → modèle USDZ de 4,7 Mo (32 620 triangles) en 46 s en détail `medium`, fond retiré, forme
et texture fidèles.
