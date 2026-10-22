# Suivi local avec Phoenix

Ouvrir <http://127.0.0.1:6006>, puis le projet **LAB-local**. Chaque trace représente une exécution ; ses étapes montrent les durées, erreurs et compteurs disponibles. La recette `PHOENIX-001` relie une recherche sur les deux documents fictifs et une génération de trois règles de rédaction. Son identifiant et ses résultats sont conservés dans `docs/recettes/phoenix-001.json`.

## Ce qui est effectivement suivi

| Composant | Mesures |
|---|---|
| Recherche documentaire | Durée, erreur d’authentification ou de traitement, identifiant de brief UUID lorsqu’il est transmis |
| Calcul des vecteurs Ollama | Durée, modèle, échec éventuel ; aucun texte ni vecteur copié |
| Récupération Qdrant | Durée, nombre de résultats et identifiants des documents fictifs |
| Génération de l’atelier Ollama | Modèle, durée, tokens d’entrée et de sortie fournis par Ollama, identifiants Paperclip sur les prochains runs de l’atelier |

Les quatre agents Codex et n8n ne sont pas automatiquement instrumentés. Leurs conversations, coûts et anciennes campagnes n’apparaissent pas magiquement dans Phoenix. La recette exécutée ici est un appel réel RAG → Ollama depuis un superviseur de test, sans réveil d’agent Paperclip. L’atelier était en pause avant la modification et y reste ; seul son environnement Python a été adapté pour les prochaines exécutions.

## Protection des contenus

L’instrumentation est manuelle et n’exporte que les attributs autorisés. Aucun brief, prompt, réponse du modèle, extrait documentaire, clé HTTP ou message d’exception n’est exporté. Une erreur contient seulement sa classe et le statut ; les événements d’exception et piles sont désactivés. Un test avec des sentinelles privées a confirmé leur absence des traces reçues. Les traces conservent tout de même des identifiants techniques : ce ne sont pas des données anonymes.

Phoenix écoute uniquement sur `127.0.0.1:6006`. L’authentification est désactivée pour ce pilote accessible au compte local ; l’instance ne doit pas être exposée à distance avec cette configuration. Télémétrie Phoenix désactivée, stockage SQLite dans le volume `ai-company-lab_phoenix_data`, politique par défaut configurée à sept jours. La suppression à échéance n’a pas été éprouvée par un test de sept jours. Le redémarrage conserve les traces : ce n’est pas une sauvegarde.

## Quota, coût et panne

Les appels locaux de cette recette n’utilisent pas Codex. Les tokens affichés sont ceux d’Ollama, pas ceux du quota de ce chat. La consommation électrique et le coût du matériel ne sont pas mesurés ; `local_compute_unpriced` signifie **coût non chiffré**, sans montant monétaire nul inventé. Les coûts d’abonnement Codex restent à rapprocher avec les mesures réellement disponibles dans Paperclip.

L’export est asynchrone, avec une file mémoire bornée et un délai court. Le service documentaire continue à répondre lorsque Phoenix est arrêté ; cela a été testé. Des traces peuvent être perdues durant une panne ou à l’arrêt brutal d’un processus : aucun journal durable ni rejeu automatique n’est fourni. Pour arrêter la capture, arrêter Phoenix ; pour retirer l’instrumentation elle-même, revenir au commit précédent et restaurer les dépendances/configurations correspondantes. Ne pas supprimer les volumes pour un simple arrêt.

## Refaire la recette

Depuis ai-company, utiliser `.runtime/rag-venv/bin/python ops/tester-observabilite.py`. Cela effectue une recherche authentifiée sur le corpus fictif puis une génération locale, sans publication. Le fichier de recette est remplacé par le dernier essai ; Git conserve le point de contrôle validé. Vérifier ensuite la réception effective des cinq étapes dans Phoenix : un export demandé ne prouve pas à lui seul leur conservation.

Versions figées : Phoenix **20.23.0**, image par empreinte ; SDK et exportateur HTTP OpenTelemetry **1.45.1**. Les dépendances sont installées dans `.runtime/rag-venv`, pas dans le Python système.

Sources officielles : [déploiement Docker Phoenix](https://arize.com/docs/phoenix/self-hosting/deployment-options/docker), [OpenTelemetry OTLP](https://opentelemetry.io/docs/specs/otlp/). La réception protobuf et les routes de lecture ont été contrôlées dans le code et l’API de la version installée.

LAB-43 en cours : [suivi de consommation et alertes](USAGE_COUTS_ALERTES.md) ajouté aux prochaines étapes du parcours réutilisable. 116 tests ciblés réussis, deux alertes techniques reçues dans Paperclip sans appel modèle ; rapport historique disponible. Plafonds par version et contrôles entre runs, pas de quota compte ou montant facturé déduit. LAB-42 reste ouvert ; priorité actuelle à l’usage puis l’interface.
