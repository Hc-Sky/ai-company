# Préparer une ancienne configuration après des retraits — LAB-51

La préparation conserve ensemble les retraits de l’archive, son garde-fou archivé, le registre actuel fiable et le garde-fou local actuel. Les contextes et catalogues absents ou désactivés aujourd’hui restent désactivés dans le candidat. Un fichier candidat n’est jamais activé automatiquement.

## Procédure opérateur

Depuis la racine du projet, tester une archive et exporter sa configuration vérifiée dans un **nouveau dossier** :

```sh
.runtime/rag-venv/bin/python ops/sauvegarder-restaurer-lab.py --archive CHEMIN_ARCHIVE_CHIFFREE --report docs/recettes/rapport-restauration-operateur.json --test-id RESTORE-OPERATEUR --export-config "$PWD/.runtime/restore-candidates/reprise-operateur"
```

L’archive est authentifiée, ses empreintes contrôlées et ses données restaurées dans des services isolés. Les applications restaurées ne démarrent pas. Le dossier privé contient la configuration et le garde-fou archivés, un reçu et aucune clé de chiffrement.

Prévisualiser avec le registre actuel fiable (par défaut la configuration active) :

```sh
.runtime/rag-venv/bin/python ops/reconcilier-restauration.py --candidate "$PWD/.runtime/restore-candidates/reprise-operateur"
.runtime/rag-venv/bin/python ops/reconcilier-restauration.py --candidate "$PWD/.runtime/restore-candidates/reprise-operateur" --prepare
```

Un changement des registres après l’aperçu impose un nouvel aperçu. Le candidat et son reçu portent `activation_allowed: false`. La configuration active ne change pas. L’option `--current` permet de désigner une copie actuelle fiable située dans le projet ; ne jamais choisir le registre ancien du paquet comme autorité actuelle.

## Garde-fou local

Chaque nouveau retrait conserve aussi une interdiction dans `.runtime/missions/withdrawal-floor.json`, avant de remplacer la configuration. Une interruption entre les écritures entraîne un refus documentaire jusqu’à réconciliation. Les recherches refusent une configuration qui omet un retrait encore connu du garde-fou. Un garde-fou existant illisible ou modifié en lien symbolique entraîne également un refus.

Ce fichier et les plans privés entrent dans les sauvegardes. Il ne faut jamais écraser le garde-fou actuel avec celui d’une ancienne archive. Si le registre actuel **et** le garde-fou disparaissent ou reviennent tous deux à une ancienne version, le système ne peut pas deviner les retraits perdus : une référence récente fiable, conservée séparément, est nécessaire. Cette protection ne résiste pas à un administrateur modifiant tous les fichiers de contrôle.

## Preuves et périmètre restant

[RESTORE-007](recettes/restauration-007-ancienne-archive.json) restaure réellement l’archive chiffrée RESTORE-006. [La recette LAB-51](recettes/reconciliation-051.json) lui applique un registre actuel **témoin**, simulant un retrait postérieur et un contexte désactivé : le candidat conserve les refus et la configuration active reste inchangée. Les 98 tests ciblés passent. Aucun appel à un modèle de génération ni retrait métier.

Cette étape prépare uniquement la configuration documentaire. La remise en service complète des anciennes bases, la revue des copies historiques, l’effacement physique, les autres outils de lecture et la récupération sur une autre machine restent à qualifier. LAB-42 reste en cours.

La nouvelle sauvegarde [RESTORE-008](recettes/restauration-008.json) a également été restaurée avec succès : quatre collections, 76 fragments, huit historiques Git. Le superviseur rechargé est vérifié ; services prêts après levée de la maintenance.
