# Connaissances et permissions — LAB-42 en cours

Le parcours des missions réutilisables lie désormais chaque mission à un contexte, un catalogue, l'empreinte du manifeste et une collection précise. Cette liaison est créée par le superviseur à partir de la configuration opérateur ; aucun champ de la demande utilisateur ne peut nommer une collection ou remplacer cette autorisation.

## Contrôles mis en place

Les sources originales et le manifeste doivent exister, respecter leurs empreintes, avoir une version et une date d'observation. Les liens symboliques et chemins hors du corpus sont refusés. Seules les classifications déjà prises en charge, `public_business` et `user_provided`, sont admises. Cette classification déclarée ne détecte pas automatiquement les informations confidentielles.

Une validité maximale de 30 jours est configurée pour les catalogues actuels. Une date périmée ou anormalement future bloque leur utilisation ; la date n'est pas avancée automatiquement. Cette durée est un seuil de révision opérateur, aucune garantie que les informations commerciales restent exactes pendant 30 jours. Les dates de collecte restent celles des observations originales. Aucune nouvelle navigation sur les sites n'a eu lieu pour cette recette.

Avant une recherche, l'intégralité des fragments de la collection doit correspondre aux documents autorisés : identifiant, texte, empreinte, version, classification, URL et numéro du fragment. Un fragment supplémentaire, manquant ou dupliqué provoque un refus. Les résultats de la requête sont vérifiés à nouveau avant transmission. Une liste d'identifiants hors contexte est rejetée avant tout calcul d'embedding.

La liaison et les fichiers originaux sont revérifiés avant les étapes des agents, au lancement approuvé et à la validation finale du résultat. Une nouvelle version active, un document supprimé ou un contexte désactivé invalident les anciennes missions encore ouvertes : un nouveau cadrage est nécessaire. Une mission déjà approuvée reste une preuve historique, sans réécriture de son résultat. Une modification pendant un appel en cours ne permet pas de retirer les informations déjà lues ; elle bloque la suite ou la validation.

## Réviser un catalogue

Créer un nouveau dossier de sources et un nouveau manifeste avec les versions, dates et empreintes correspondantes. Un document retiré ne doit pas figurer dans ce nouveau manifeste. Prévisualiser, puis activer explicitement en maintenance :

```sh
.runtime/rag-venv/bin/python ops/reviser-catalogue.py --context laboratoire --manifest projects/NOUVEAU_DOSSIER/sources-manifest.json --collection lab_reference_002
.runtime/rag-venv/bin/python ops/gerer-laboratoire.py maintenance
.runtime/rag-venv/bin/python ops/reviser-catalogue.py --context laboratoire --manifest projects/NOUVEAU_DOSSIER/sources-manifest.json --collection lab_reference_002 --activate
.runtime/rag-venv/bin/python ops/gerer-laboratoire.py start
```

L'activation refuse les missions actives et la réutilisation d'une collection déjà déclarée. Le nouvel index est construit et contrôlé avant le remplacement atomique de la configuration. Une erreur de construction laisse la version active précédente ; un changement concurrent de configuration est préservé. Les catalogues partagés entre plusieurs contextes exigent une revue spécifique et sont refusés par ce parcours simple.

Les anciens index, espaces de mission et sauvegardes sont conservés pour l'historique. Le retrait d'un document des nouvelles recherches n'est **pas un effacement physique de toutes ses copies**. Une politique de conservation et de purge reste à définir avant données sensibles. Un index candidat incomplet après erreur doit être examiné avant une nouvelle tentative ; aucune ancienne collection n'est écrasée ou supprimée automatiquement.

## Preuves

[connaissances-042.json](recettes/connaissances-042.json) contient la recette avec Qdrant et Ollama réels : deux contextes témoins, faits de référence, refus hors contexte, modification, suppression, expiration, altération d'index, changement de version et retrait d'un document. Les sources témoins et collections temporaires ont été supprimées après le test. Les deux catalogues actifs existants ont aussi été vérifiés : deux documents du laboratoire et onze observations La Belle Table.

Rejouer avec `.runtime/rag-venv/bin/python ops/tester-connaissances.py`. Cela utilise les embeddings locaux, sans génération ni appel Codex, et ne modifie pas les sources métier. Les tests ciblés couvrent aussi l'échec d'activation, un changement concurrent et le refus de valider un résultat sans liaison documentaire. Le corpus témoin vérifie la restitution et les droits de recherche ; il ne constitue pas une évaluation générale de la qualité des réponses d'un modèle.

## Ce qui reste à faire dans LAB-42

Les contrôles ci-dessus s'appliquent au superviseur documentaire. Ils ne sont pas une frontière de sécurité entre utilisateurs du Mac. Qdrant reste un service local accessible à l'opérateur ; un programme ayant ses propres accès peut contourner le superviseur. L'ancienne API RAG de démonstration reste limitée à son corpus fictif ; elle n'est pas une API multi-entreprises.

Il reste à éprouver l'isolation des lectures de fichiers des agents vis-à-vis des autres projets et des secrets, puis la révocation et la conservation des copies. Les seuls prompts et l'interdiction du réseau ne suffisent pas. **Aucune donnée confidentielle n'est autorisée à ce stade ; LAB-42 reste en cours.** Les contextes PY et intégrations métier restent désactivés ou reportés.

## Isolation des commandes ajoutée

Les commandes des nouvelles missions bénéficient désormais d’un profil de lecture limité et d’écriture dans execution/, testé avec témoins puis un run Paperclip réel (LAB-48). Voir [les preuves, incidents et limites](ISOLATION_COMMANDES.md). Cela ne qualifie pas tous les autres outils de lecture du client ni la conservation des copies ; LAB-42 reste en cours.

## Retrait documentaire ajouté

Un registre par contexte et identifiant empêche la réutilisation d’une source retirée, y compris sous une nouvelle version. Le retrait est prévisualisé et appliqué explicitement en maintenance. L’inventaire indique les copies sources connues et les catégories historiques à examiner. Les copies ne sont pas effacées par cette opération. Voir [la procédure et les preuves LAB-50](RETRAIT_CONSERVATION.md). LAB-42 reste en cours.
