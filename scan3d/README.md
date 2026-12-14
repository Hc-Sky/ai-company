# Scans 3D des plateaux

Outils de la chaîne photo → modèle 3D (projet du 24 novembre 2026). Consignes de prise de vue et principes : documents
« Cahier des charges — prise de vue 3D des plateaux » et « Plateaux en 3D — comment ça marche » (Claude Docs).

Les photos et les modèles restent hors Git, dans `~/Documents/Travail/La Belle Table/Scans 3D/<date>_<objet>_<n°>/` (`chemins.SCANS3D`).
Le labo envoie ses vidéos par le **Dépôt 3D** (`/depot3d`, `coordination/depot3d.py`) : elles arrivent contrôlées dans `Scans 3D/depots/<date-heure>_<plateau>/`
(`bas.mov`, `milieu.mov`, `haut.mov`, `depot.json`). Guide du labo : `Scans 3D/guide-labo-3d.pdf`.
Dès que les trois vidéos passent le contrôle, la **chaîne 3D** (`coordination/chaine3d.py`) tourne sur le Mac, un plateau à la fois :
photos (40 par tour), Object Capture (`full`), GLB et USDZ à l'échelle donnée par le labo, rendus crème, yacht et riviera.
L'utilisateur valide ou refuse sur `/site/3d` ; validé, le plateau est copié dans `Scans 3D/modeles/<plateau>/` (ancienne version
dans `modeles/.anciens/`). Rien ne part vers le site à cette étape.

| Outil | Usage |
| --- | --- |
| `reconstruire.swift` | `swift scan3d/reconstruire.swift <photos> <modele.usdz \| dossier OBJ> [--detail medium] [--sans-masque] [--ordre libre]` : Object Capture d'Apple, sur le Mac, sans envoi en ligne. `medium` pour le web, `full`/`raw` pour les rendus. |
| `video-vers-photos.swift` | `swift scan3d/video-vers-photos.swift <dossier de sortie> <tour1.mov> [tour2.mov …] [--par-tour 30]` : plateau tournant filmé, téléphone fixe, une vidéo par hauteur. Tire 30 photos par tour en gardant à chaque fois la plus nette de trois images voisines, et signale les tours trop flous. Sans ffmpeg. |
| `disque-gradue.swift` | `swift scan3d/disque-gradue.swift <sortie.pdf>` : disque A4 (24 repères à 15°, 36 à 10°) qui remplace le plateau tournant pour un essai. Imprimer à 100 %. |
| `vers_web.py` | `blender --background --python scan3d/vers_web.py -- <modele> <sortie.glb> [--triangles 40000] [--texture 2048] [--taille-cm 3]` : garde la plus grande pièce, pose l'objet au sol, allège, exporte un GLB compressé (Draco, textures JPEG) ; `--usdz <sortie.usdz>` exporte aussi ce modèle allégé en USDZ (AR iPhone, ≈ 3 Mo). |
| `mise_en_scene_lbt.py` | `blender --background --python scan3d/mise_en_scene_lbt.py -- <modele.usdz> <sortie.png> <creme\|yacht\|riviera> [taille_cm] [rotation_hdri] [cadrage]` : rendu dans un décor La Belle Table (≈ 30 s, GPU). Décors, HDRI et textures hors Git dans `Scans 3D/bibliotheque` (ou `SCAN3D_BIBLIOTHEQUE`). |
| `plateau_virtuel.py` | `blender --background --python scan3d/plateau_virtuel.py -- <ingredient> <sortie.glb>` : plateau de démonstration 38 × 28 × 5,5 cm composé à partir d'un ingrédient scanné (copies liées). |
| `essai_synthetique.py` | `blender --background --python scan3d/essai_synthetique.py -- <dossier> [--video]` : 82 photos d'un objet virtuel selon le protocole, ou avec `--video` trois vidéos de plateau tournant, pour éprouver la chaîne sans vraies photos. |

Prérequis : Mac Apple Silicon (Object Capture pris en charge, vérifié sur le M5), Blender (`brew install --cask blender`,
5.3 installé le 24 novembre). Capture guidée : iPhone 14 Pro (LiDAR) avec Reality Composer ; les iPad non Pro font des photos à la main.

Essai du 24 novembre : 82 photos virtuelles → modèle USDZ de 4,7 Mo (32 620 triangles) en 46 s en détail `medium`, fond retiré, forme
et texture fidèles.

Suite du 24 novembre : tomate virtuelle en GLB web de 0,31 Mo ; plateau virtuel composé (43 objets) de 0,33 Mo, affiché dans l'essai
`essais/modele-3d/` du dépôt du site (photo d'abord, 3D au clic, three.js).

Essai du 27 novembre : méthode vidéo (plateau tournant, téléphone fixe sur trépied, trois tours de 30 à 40 s). Trois vidéos
virtuelles de 5 s → 90 photos en 7 s → modèle USDZ complet en 31 s (`reconstruire.swift`, ordre plateau tournant, objet isolé).
Un fond uni et mat est indispensable : le décor reste fixe pendant que l'objet tourne. La capture guidée de Reality Composer ne
convient pas à cette méthode (elle suit le mouvement du téléphone). Premier essai réel (9 photos d'une pomme prises à la main) :
échec d'Object Capture, trop peu de photos et trop d'écart entre elles.
