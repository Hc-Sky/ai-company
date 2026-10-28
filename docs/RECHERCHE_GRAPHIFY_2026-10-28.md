# Graphify — complément d’étude du 28 octobre 2026

## Portée réelle

Recherche documentaire sur les sources officielles : README, architecture, sécurité et protocole de benchmarks du dépôt Graphify-Labs/graphify (branche v8 présentée par GitHub), plus documentation du produit. Aucun logiciel installé, aucun corpus du projet indexé, aucun benchmark reproduit. Ce document n’est pas un audit du code ni une qualification de sécurité.

## Fonctionnement et données

Le [schéma officiel](https://docs.graphify.com/concepts/architecture) décrit l’extraction locale de fonctions, classes, imports et appels, puis leurs liens et références. L’extraction sémantique de documents et médias est un chemin distinct pouvant utiliser un fournisseur de modèles. Les relations portent une provenance ; certaines sont inférées. Leur présence ne garantit pas leur exactitude. La structure statique ne décrit pas nécessairement les effets observables à l’exécution.

La [politique de sécurité](https://github.com/Graphify-Labs/graphify/blob/v8/SECURITY.md) distingue extraction locale, traitement sémantique, acquisition de liens et serveur MCP HTTP optionnel. Une installation locale ne suffit donc pas à conclure que toutes les utilisations restent hors réseau. Pour notre éventuel essai, choisir exclusivement les sources autorisées et le traitement du code sans modèle ; exclure .runtime, secrets, sauvegardes et corpus privés. Cette exclusion serait à vérifier dans l’essai, pas supposée acquise.

## Ce que les chiffres prouvent, et ne prouvent pas

Les [benchmarks de l’éditeur](https://github.com/Graphify-Labs/graphify/blob/v8/BENCHMARKS.md) incluent des tests de mémoire conversationnelle, pas uniquement du code. Ils restent produits par le projet lui-même. Sur LongMemEval-S, Graphify et le RAG dense affichent le même score de 76 %. Sur ERPNext, les six questions du protocole donnent 82 % de couverture des faits, contre 70,8 % pour la recherche/lecture, avec environ 140 000 tokens par question côté Graphify. Cet échantillon ne démontre pas une économie générale sur notre dépôt.

Corriger la première appréciation : Graphify n’est pas exclusivement un outil de code ; l’intérêt pour des recherches relationnelles et des conversations mérite une comparaison. Les résultats publiés ne justifient toutefois pas de remplacer automatiquement Qdrant ni notre gestion de sources et de droits.

## Hypothèses utiles pour notre projet

- Développement : retrouver où une décision de mission est appliquée, quels fichiers relient n8n au superviseur, et quelles fonctions seraient affectées par une évolution du portail.
- Futur ERP : explorer les relations techniques entre réservation, livraison et facturation, une fois son code disponible.
- Documents : examiner des relations entre procédures et décisions validées sur un corpus autorisé ; ne pas supposer que les entités métier, les dates et les droits se construisent correctement sans recette.

Hermès porterait le dialogue, OmniRoute les modèles, Graphify une recherche relationnelle éventuelle ; Qdrant conserve aujourd’hui la recherche sémantique qualifiée. Ce sont des rôles proposés, pas une intégration livrée. Graphify peut aussi servir ponctuellement au développement sans devenir un service permanent de l’application.

## Essai recommandé et critère de choix

Préparer dix questions avec réponses et références connues avant toute indexation. Utiliser un export contrôlé de fichiers sources, sans installer le connecteur dans les agents actifs. Comparer recherche classique, recherche vectorielle pour les documents et graphe selon les questions pertinentes : exactitude, références, éléments manquants, tokens totaux, durée de construction, durée de réponse et comportement après modification d’une source.

Inclure dans le coût la construction et les mises à jour du graphe, ainsi que les appels du modèle qui lit ses résultats. Refuser de valider un gain si une baisse de tokens masque une réponse incorrecte ou incomplète. Adopter seulement si ce gain est observé sur plusieurs questions utiles. À ce jour, aucune économie Graphify n’a été mesurée dans ai-company.
