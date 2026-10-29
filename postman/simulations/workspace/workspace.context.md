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
