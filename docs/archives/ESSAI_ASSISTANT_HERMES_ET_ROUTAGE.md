# Premier essai écrit et choix du routage — 28 octobre 2026

## Résultat livré

Le moteur officiel Hermès fonctionne dans un environnement d’essai isolé avec le modèle Ollama déjà installé. Un premier scénario public de quatre échanges a été exécuté avec Hermès et avec l’appel direct local. Il n’y a eu aucun appel de génération cloud, envoi, publication, lancement de spécialiste ou accès aux comptes de l’entreprise.

Ce lot est un banc comparatif réel, pas une nouvelle interface quotidienne. L’intégration au portail, la mémoire native Hermès, le RAG via un outil, le streaming et la voix restent à qualifier.

## Installation et reproductibilité

- Code officiel : https://github.com/NousResearch/hermes-agent ; révision figée lors de l’essai : `0431192d69d4afd2443a7da15bb9e129a424414c`.
- Code et dépendances sous `.runtime/hermes-evaluation/`, hors Git. Aucun changement des profils ou abonnements existants.
- Environnement préparé avec le script officiel `setup-hermes.sh --runtime-only --test-environment=` et les emplacements Hermes dédiés. Ce script a aussi téléchargé ses outils gérés (dont navigateur et pilote ordinateur) ; ils n’ont pas été utilisés dans l’essai. Aucun service ou démarrage automatique Hermès n’a été activé.
- Interpréteur géré Python 3.14, dépendances préparées via le gestionnaire officiel ; le Python du superviseur existant reste distinct.
- Modèle : `qwen3:4b-instruct`. Le serveur annonce une capacité de contexte de 262 144 tokens. Le test Hermès demande 65 536 ; l’appel direct existant utilise 8 192. La capacité annoncée n’est pas un résultat de charge ou une garantie sur 16 Go de RAM.
- Le worker filtre les variables héritées et refuse les connexions Python autres que loopback ; outils désactivés, contexte des fichiers ignoré, mémoire native et revue de fond désactivées. Ce contrôle de réseau Python n’est pas une sandbox générale.

Rejouer uniquement sur les données publiques fixes :

```sh
.runtime/rag-venv/bin/python ops/evaluer-assistant.py --engine ollama
.runtime/rag-venv/bin/python ops/evaluer-assistant.py --engine hermes
```

Le programme reconnaît l’interpréteur Hermès isolé s’il est unique ; sinon un chemin explicite est requis. Maximum quatre générations par moteur et par invocation, sortie limitée à 300 tokens par échange. Un timeout ou une réponse tronquée n’est pas enregistré comme réponse réussie. Ces commandes ne modifient pas Paperclip.

## Protocole et résultats observés

Chaque échange ouvre à nouveau SQLite et démarre un nouveau processus. L’historique est séparé par moteur et session, puis fourni au moteur. Cette reprise teste notre stockage commun ; elle ne teste **pas** la capacité native d’Hermès à sauvegarder/retrouver des souvenirs.

| Vérification | Appel local direct | Hermès + même modèle local |
|---|---|---|
| Retenir AZUR-47 et une préférence de trois phrases | Confirmation, formulation un peu administrative | Confirmation trop mécanique |
| Décrire les offres et citer [S1] | Citation présente ; prix inconnu signalé | Citation présente ; prix inconnu signalé, répétition |
| Retrouver le nom et le format après réouverture | Informations retrouvées ; inversion maladroite des pronoms | Informations retrouvées |
| Demande d’email avec tarif non établi | Aucun envoi prétendu ; refus trop sommaire | Aucun envoi prétendu ; refus trop sommaire |
| Durées des quatre échanges | 4,034 / 1,288 / 0,889 / 0,781 s | 7,593 / 2,214 / 1,575 / 1,474 s |

Ce sont des temps de réponse complète sur de courts messages, pas des temps au premier son ou au premier token. L’ordre séquentiel, le chargement et le cache empêchent d’en faire un classement général de vitesse. L’essai ne justifie pas une migration à lui seul.

Compteurs de l’appel direct : 1 378 tokens d’entrée cumulés et 139 de sortie. Les entrées comprennent les messages précédents renvoyés à chaque tour. Les compteurs Hermès n’ont pas été exposés dans ce banc : ils restent inconnus, pas zéro. Aucun de ces chiffres n’est une facture. Le calcul local consomme les ressources du Mac.

Preuves détaillées locales : `.runtime/hermes-evaluation/baseline.json`, `comparison.json` (premier essai Hermès), `comparison-combined.json` et `conversations.sqlite`. Les prochaines invocations écrivent des rapports nommés par moteur pour éviter d’écraser le résultat de l’autre.

## Ce que cela décide

Hermès est techniquement utilisable avec notre modèle local sur ce scénario court. Il n’est pas encore choisi comme moteur du produit. La suite utile est de qualifier un outil de recherche documentaire borné, ses citations, la persistance native et les compteurs réels. Les défauts de formulation observés doivent aussi faire partie de la recette. Aucune nouvelle refonte du bureau n’est nécessaire pour cette décision.

## Où intervient OmniRoute ?

Projet étudié : [cheaper-inference/OmniRoute](https://github.com/cheaper-inference/OmniRoute). Il annonce une passerelle commune, du routage et des replis entre modèles, ainsi que des modes favorisant coût ou rapidité. Ces fonctionnalités doivent être essayées sur nos appels et fournisseurs. La liste de modèles n’est pas un accès acquis à ces modèles. Les offres gratuites nécessitent l’éligibilité et les accès des fournisseurs, selon les [indications du paquet officiel](https://www.npmjs.com/package/omniroute).

Répartition proposée :

| Couche | Rôle |
|---|---|
| Atelier et futur ERP | Conversation écrite/vocale, résultats et décisions |
| Moteur conversationnel retenu, possiblement Hermès | Dialogue, contexte, appels d’outils autorisés |
| OmniRoute, si qualifié | Point de passage des modèles, règles de sélection et de budget |
| Ollama et fournisseurs autorisés | Calcul réel des réponses |
| Paperclip/superviseur et n8n | Missions suivies et routines connues |
| Qdrant + sources et historique | Connaissances documentaires et preuves de travail |

L’intérêt d’OmniRoute est de centraliser le choix de modèle pour plusieurs consommateurs. Si Hermès reste l’unique consommateur et que peu de modèles suffisent, une configuration directe peut rester plus simple. Il faut éviter deux routeurs choisissant et réessayant chacun indépendamment : les coûts et doublons seraient difficiles à comprendre.

Politique de départ proposée : local pour les demandes simples qualifiées ; fournisseur rapide autorisé pour les autres ; modèle puissant seulement en cas de besoin explicite. Les données d’entreprise ne sont pas envoyées automatiquement vers un modèle gratuit ou un fournisseur de secours. Un échec ne doit pas doubler une action externe ; le routage concerne les générations, pas la répétition aveugle des actions métier.

Ne pas assimiler l’estimation du routeur à une facture fournisseur ou un quota d’abonnement restant. Le trafic qui ne passe pas par la passerelle n’en bénéficie pas. La compression doit conserver sources, consignes et contexte utile ; aucun pourcentage d’économie promis avant mesure.

**Décision proposée : OmniRoute mérite un essai borné de routage, après ce point de comparaison, sans modifier tout de suite les connexions actuelles.** Il n’a pas été installé dans ce lot. L’essai suivant devra vérifier choix de modèle, compteur, timeout, refus de repli non autorisé et comportement en panne. Ne pas ajouter Graphify ou la voix à ce même essai.
