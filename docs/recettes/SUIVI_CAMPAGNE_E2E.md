# Suivi de campagne — 21 octobre 2026

Les cinq services locaux ont répondu HTTP 200 avant le test : Paperclip, n8n, Qdrant, Ollama et API documentaire. Les sources RAG ont été interrogées de nouveau et déposées dans projects/campaign-demo/recette-e2e/contexte-sources.json.

Consolidation confirmée : dépôt principal 2bb5f06, dépôt de campagne 11811d8. Ces deux historiques restent distincts.

## Démarrage contrôlé

Tâche mère CMO : LAB-9, bc8600aa-c3cb-4839-82f0-484b941c0aee.

La première demande de lancement n’a créé aucune exécution : le serveur exige wakeOnDemand même pour l’invocation manuelle. La tâche existante a été réutilisée sans doublon. Pour le lancement accepté, cette option a été activée uniquement pendant la demande puis immédiatement remise à false. Les réveils périodiques sont restés désactivés. L’agent sera remis en pause et ses instructions initiales restaurées après chaque run contrôlé.

Le fichier e2e-campagne-001.json conserve les IDs et résultats effectifs. Les livrables précédents ne doivent pas être confondus avec les nouveaux fichiers de recette-e2e/.

## Clôture technique

Le CMO a produit son plan mais son run a atteint le timeout ; la délégation est bloquée par la sandbox réseau. Writer puis QA ont été lancés par l’opérateur. Trois textes PASS ; B1 documentaire levé à la relecture ciblée. Les quatre artefacts attendus existent, plus les preuves et le rapport initial conservés. Campagne assistée : PASS ; autonomie : non validée ; décision humaine : en attente sur LAB-9. Les agents sont en pause et leurs instructions et délais initiaux ont été restaurés.
