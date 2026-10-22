# Contrôle des entrées de mission — LAB-52, suite LAB-42

Avant chaque étape du parcours réutilisable, le précontrôle examine les métadonnées des fichiers de la mission. Le lanceur recommence ce contrôle avant de démarrer Codex. Il refuse :

- Tout lien symbolique, y compris cassé, interne ou pointant vers un dossier.
- Tout fichier régulier possédant plusieurs liens physiques, même si la seconde entrée est extérieure.
- Tout fichier spécial (tube nommé, socket, périphérique).
- Toute entrée `.codex`, `.agents` ou `AGENTS.md`, même imbriquée ou avec une variante de casse.
- Un arbre dépassant 5 000 entrées ou 32 niveaux sous le dossier de mission.

Le contrôle parcourt les sous-dossiers, y compris les métadonnées Git locales, sans lire le contenu des fichiers. Le dossier doit toujours avoir la forme d’une mission enregistrée et sa sortie `execution/` doit être un vrai dossier. Un refus arrête l’étape avant le démarrage de Codex ; aucun nettoyage ni réparation automatique n’est réalisé. L’opérateur examine alors la mission et la prépare à nouveau si nécessaire.

## Preuves

La [recette LAB-52](recettes/entrees-mission-052.json) vérifie onze contrôles sur des fichiers témoins, puis la compatibilité des cinq dossiers existants par lecture de métadonnées uniquement. Les témoins sont supprimés. Rejouer :

```sh
.runtime/rag-venv/bin/python ops/tester-entrees-mission.py
```

Les 105 tests ciblés passent, dont le refus avant toute invocation du client. La [recette système](recettes/isolation-commandes-042.json) repasse ses douze contrôles macOS après cette évolution, sans modèle. Le lien symbolique de cette recette est volontairement créé après le précontrôle pour vérifier aussi le refus par le système d’exploitation pendant une commande.

Aucun fichier métier modifié, aucune génération IA et aucun ancien traitement relancé. L’ancienne recette Paperclip LAB-48 reste une preuve historique du parcours de commandes ; aucun nouvel appel modèle de bout en bout n’est revendiqué pour LAB-52.

## Limites maintenues

C’est un contrôle préalable de la structure du dossier, pas une frontière globale de sécurité. Un processus concurrent de confiance peut encore modifier l’arbre après examen ; le contrôle ne garantit pas une photographie atomique, ne lit pas les fichiers pour détecter des secrets et ne découvre pas les copies ordinaires d’un contenu. Les commandes restent protégées par le profil système déjà éprouvé. Les outils natifs, le client Codex complet et les intégrations doivent encore être qualifiés séparément avant l’arrivée de données confidentielles.

La [documentation officielle OpenAI sur les permissions](https://learn.chatgpt.com/docs/permissions) distingue les commandes locales isolées des connecteurs, MCP, navigateur et communications du client. La réussite de ce contrôle ne qualifie pas ces autres surfaces. LAB-42 reste en cours et PY reste désactivé.

La sauvegarde [RESTORE-009](recettes/restauration-009.json) a été restaurée avec succès : quatre collections, 76 fragments et huit historiques Git. Maintenance levée, services prêts et cinq agents en pause.
