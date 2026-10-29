# Recette de transmission d’un dossier

Simulation locale uniquement. Aucun workspace Postman lié, aucune publication ni connexion à un compte n’est requise. Un mock propriétaire existant n’a pas été recherché ; le substitut décrit le sous-ensemble du contrat Paperclip utilisé par `coordination.portal.create` et `native_issue`, vérifié dans le code local et les fixtures du portail. Les routes non couvertes retournent 501.

Depuis la racine du dépôt, avec Postman CLI 1.80.0 ou version compatible :

```sh
postman simulation run postman/simulations/workspace/workspace.sim.yaml --port 4491 --output ndjson --no-history
```

Dans un autre terminal :

```sh
.runtime/rag-venv/bin/python -m unittest tests.run_workspace_simulation -q
```

Les tests utilisent des bases SQLite et reçus temporaires, le client HTTP réel de Paperclip pointé vers `http://127.0.0.1:4491/paperclip/api`, et aucune génération de modèle. Deux cas : succès avec rechargement et répétition (un seul POST natif), puis réponse 503 après création du témoin (aucune seconde création autorisée). Les événements `request` doivent confirmer les routes `/api/companies/company/issues` et `/api/issues/...`, pas seulement le démarrage de la simulation. Arrêter par Ctrl+C à la fin.

La recette navigateur complémentaire du 29 octobre a utilisé le portail sur 8014 avec données temporaires et ce même substitut HTTP ; ce service de recette a été arrêté. Les restrictions supplémentaires de cette instance ne modifient pas le service normal 8012. Les résultats ne qualifient pas la disponibilité du vrai Paperclip ni l’exécution d’un cadrage par un spécialiste.

Extension SEO du 29 octobre : la même commande lance désormais quatre tests. Les deux nouveaux cas passent par les routes de préparation métier : un choix complet reste lié au dossier après transmission HTTP (un seul POST natif, marqueur serveur conservé) ; un document non désigné bloque le dépôt avant tout POST. Les deux documents de ces tests sont des fixtures locales de catalogue, pas des données acquises auprès d’un fournisseur. Aucun appel modèle. La simulation reste en routage par chemin, puisque le client de recette utilise déjà sa base locale explicite et que la configuration de production n’est pas modifiée.

Extension apports de contexte du 29 octobre : six tests au total. Un fichier réellement extrait passe par le dépôt HTTP, reste associé à son dossier et est copié dans les sources figées du worker ; répéter le lancement ne fait qu’un POST natif. Dans l’autre cas, le substitut crée le témoin puis renvoie 503 : l’apport reste consultable, le dossier n’est plus modifiable et un second lancement est refusé sans deuxième POST. Les événements de la simulation confirment des requêtes natives réelles vers le substitut ; aucun spécialiste ou fournisseur de modèle n’est appelé.
