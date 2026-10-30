# Ajouter le contexte manquant à une mission

Disponible dans la Bibliothèque de L’Atelier, depuis le bureau ou depuis un dossier. La [bibliothèque visuelle du 30 octobre](BIBLIOTHEQUE_VISUELLE_2026-10-30.md) remplace le grand formulaire initial.

1. Ouvrir « Bibliothèque » depuis le bureau ou « La bibliothèque de cette mission » depuis le dossier. Choisir une vue : vignettes, liste ou graphe.
2. Cliquer sur « Ajouter du contexte ». Choisir le dossier de destination, ou en créer un directement, puis déposer des fichiers, écrire une note ou ajouter une adresse publique. Confirmer que ces données sont non confidentielles et autorisées avant l’ajout.
3. Lire la confirmation et ouvrir les pièces dans la bibliothèque. « Prêt à lire » permet d’ouvrir le texte réellement extrait dans la fenêtre centrale. « Lecture partielle » impose de tenir compte des limites indiquées. « Texte manquant » demande une transcription ou un export textuel. Une image n’est pas analysée ; un lien reçu n’est pas encore une page consultée.
4. Écarter une pièce si elle ne doit pas entrer dans le cadrage. Cette opération conserve son original et son reçu. Pour une architecture SEO, désigner ensuite les documents décrivant le site et les offres parmi les sources disponibles, puis vérifier ces choix.
5. Confier le cadrage seulement lorsque la fiche et les sources conviennent. Les entrées sont alors figées et remises à la mission native existante. La production suit toujours le parcours de validation habituel.

Formats : TXT, Markdown, CSV et JSON UTF-8 ; corps textuel DOCX ; PDF avec texte ; ZIP contrôlé. PNG, JPEG et WebP sont reçus comme références à décrire. 8 Mio par fichier, 12 pièces par dossier, 16 Mio d’originaux et 80 000 caractères extraits. Une archive peut contenir plusieurs pièces. Les formats non pris en charge apparaissent dans le reçu ; aucune pièce n’est exécutée.

L’ajout et la prévisualisation n’appellent aucun modèle. Le cadrage ultérieur peut consommer du quota Codex. Les apports restent liés à ce dossier ; ils ne sont ni versés dans Notion ni ajoutés à la mémoire vectorielle commune. Les données confidentielles de PY attendent toujours leur qualification.

## Vérifications du lot du 29 octobre 2026

Tests serveur : 140 cas, dont 18 consacrés aux apports (accès, révisions, envois répétés, limites, archives dangereuses, DOCX, PDF, isolation entre dossiers, gel des sources et altérations).

Recette HTTP Postman : 6 cas, avec serveur Paperclip de substitution local. Deux nouveaux cas vérifient le passage fichier → dépôt natif → copie des sources, puis la conservation des apports et le blocage d’un second dépôt lorsque la réponse native est perdue. Ce résultat ne prouve pas l’exécution d’un spécialiste réel.

Recette dans le navigateur sur 8012 : texte, envoi successif d’un ZIP contenant Markdown et CSV puis d’un PDF sans texte, lien explicitement non consulté, exclusion, sélection SEO d’une pièce ajoutée. Aucun agent ni génération lancé. Les documents de démonstration sont identifiés comme tels ; ils ne créent pas d’offre commerciale.

Implémentation : contrat [CONTRAT_APPORTS_CONTEXTE.md](CONTRAT_APPORTS_CONTEXTE.md). Le stockage privé est hors versionnement ; le code, les règles, le contrat et les tests sont versionnés.
