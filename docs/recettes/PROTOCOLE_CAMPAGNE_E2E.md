# Campagne complète de recette — LAB-E2E-CAMPAGNE-001

## But

Valider une seule chaîne traçable : brief sourcé → plan du CMO → tâche Writer → revue QA → décision humaine. Aucun envoi, publication ou accès à des documents réels. Réutiliser la stratégie déjà approuvée, sans en élargir la portée.

## Entrées autorisées

Dans projects/campaign-demo : brief.md, strategie.md, validation-strategie.md et knowledge/company/presentation.md + charte.md. Le premier test de transport de contexte est LAB-8 (brief LAB-RAG-001). Les productions et le QA du 20 octobre sont des références antérieures, pas des preuves d'une nouvelle exécution intégrée.

## Livrables attendus

Créer uniquement sous projects/campaign-demo/recette-e2e/ : plan-cmo.md, brouillons-linkedin.md, controle-qualite.md et synthese-validation.md. Conserver les fichiers antérieurs intacts.

## Déroulement

1. L’opérateur crée une tâche mère CMO avec les références ci-dessus. Vérifier agent, projet, dossier et limites avant de lancer une seule exécution.
2. Le CMO produit un plan court, puis crée une tâche Writer rattachée à la tâche mère. Les références et le chemin de sortie doivent être explicites. Si l’outil de délégation ne fonctionne pas, signaler le blocage ; une création par l’opérateur sera notée comme assistance, pas comme délégation automatique réussie.
3. Writer produit exactement trois brouillons sourcés, conformes à la stratégie approuvée. Son achèvement est contrôlé avant de lancer QA.
4. QA revoit les nouveaux fichiers et fournit PASS, NEEDS_REVISION ou BLOCKED avec preuves. En cas de correction nécessaire, retour vers Writer sous le même parent, maximum une correction contrôlée pour cette recette.
5. Le CMO ou l’opérateur prépare une synthèse des livrables et limites. La tâche reste en revue en attendant la décision de l’utilisateur. Un PASS QA n’autorise pas la publication.
6. Remettre les agents en pause après les exécutions contrôlées. Ne pas activer les réveils périodiques ou à la demande pour accélérer le test.

## Critères de succès

- IDs des tâches mère, Writer et QA enregistrés et liens de parenté vérifiés.
- Chaque étape associe un agent, un résultat d’exécution et un artefact existant.
- Trois brouillons nouveaux, sources et versions citées, aucune donnée inventée.
- QA distinct du Writer et décision humaine finale séparée.
- Erreur ou quota indisponible : arrêt visible, reprise explicite ; pas de relance en boucle.
- Aucune publication, aucun envoi externe ; aucun élargissement de permissions.

## Points qui restent distincts

Cette campagne ne prouve ni mémoire de décisions entre sessions, ni routage de modèles, ni refus technique d’un connecteur de publication, ni restauration. Ces recettes seront conservées séparément. Codex reste le moteur de rédaction ; Ollama reste le moteur d’embeddings.
