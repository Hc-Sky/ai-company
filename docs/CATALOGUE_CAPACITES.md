# Catalogue des capacités — premier lot LAB-44

Le catalogue décrit les prestations réellement prises en charge. Il sert au cadrage, aux instructions de production et au contrôle ; ce n’est pas un menu qui active des outils par simple déclaration.

## Parcours quotidien

Déposer une demande dans la boîte de réception Paperclip, indiquer le contexte si nécessaire, puis répondre aux questions utiles. Le CMO choisit le parcours à partir de l’objectif et des sources. Aucune étape de routage supplémentaire n’appelle un modèle. La carte « Lancer la mission » affiche le nom du parcours et ses limites ; la validation finale reste distincte.

| Disponible | Résultat | Contrôle adapté |
|---|---|---|
| Analyse et synthèse | Réponse structurée, constats et pistes | Question centrale, sources, contradictions et inconnues |
| Benchmark et comparaison | Comparaison sur une grille commune | Critères comparables, dates, sources et limites |
| Rédaction et préparation de présentation | Note, brouillon, trame documentaire | Objectif, destinataire, contenu utilisable et affirmations vérifiées |

Depuis le 26 octobre, le benchmark utilise **CMO → RESEARCH → QA** ; analyse et contenu utilisent **CMO → WRITER → QA**. Les consignes de production et de contrôle changent selon le parcours. Les profils adaptés de Agency Agents sont ceux de `agents/missions/` : Trend Researcher, Research Synthesist et Reality Checker, révision amont `4e3ac3ca6604c75113f52c695dbddcc7af928b46`. Aucune installation globale ni activation libre de spécialistes.

## Prestations prévues

La fabrication d’un PowerPoint/PDF, le développement logiciel et les actions dans les outils d’entreprise ne sont pas disponibles dans le moteur réutilisable. Un texte pour des diapositives ou un brouillon de mail est possible ; fabriquer le fichier ou envoyer le message constitue une autre capacité.

Si le cadrage identifie une capacité indisponible, il l’explique dans Paperclip et termine avec l’état `CAPABILITY_UNAVAILABLE`, sans carte de lancement, sans production et sans question supplémentaire. Une prestation différente n’est pas substituée silencieusement. Modifier la description permet de demander un nouveau cadrage. Ce classement sémantique dépend encore du CMO : les vérifications techniques garantissent la liste des parcours exécutables, pas une compréhension infaillible de toute formulation.

## Contrat technique

`coordination/capabilities.json` conserve le statut, l’équipe, les consignes, les contrôles, les références de preuve et les limites. Le superviseur n’accepte que les trois parcours documentaires implémentés. Ajouter un profil ou changer un statut dans le catalogue ne crée pas d’adaptateur et ne donne aucun droit.

Chaque nouvelle mission conserve `capacites.json` avec ses entrées et une empreinte dans son état privé. Le superviseur vérifie le catalogue et les fichiers avant les étapes et les validations ; un changement exige un nouveau cadrage. Le plan ne peut sélectionner ni une capacité prévue, ni une équipe arbitraire. Les missions antérieures conservent leur contrat historique ; elles ne sont pas migrées silencieusement.

La consultation locale `GET http://127.0.0.1:8012/capabilities` fournit noms, statuts, équipes et limites pour la future interface. Aucune route d’activation n’est exposée. La source documentaire ou le profil externe ne peuvent pas modifier ce catalogue opérateur.

## Vérification du premier lot

154 tests ciblés passent. Deux cadrages réels dans Paperclip : LAB-65 choisit `benchmark`, affiche le parcours dans la carte et attend le lancement humain ; LAB-66 choisit `indisponible` pour une application à développer, sans question ni carte de lancement. Les deux recettes sont clôturées sans production ni approbation métier. Deux ticks supplémentaires restent inactifs. Dans LAB-65, deux commandes de vérification ont échoué dans le run puis l’agent a terminé sans aide opérateur ; les fichiers ont ensuite été validés par le superviseur. Aucun échec de run. [Preuve et consommation](recettes/capacites-064.json).

La production et le contrôle adaptés au parcours ont été vérifiés par tests locaux, sans nouveau run de production dans cette recette. Les preuves de production documentaire antérieures restent distinctes ; notamment [LAB-56 validée par l’utilisateur](recettes/lbt-presentation-056.json). Aucun contrôle nouveau de fabrication visuelle n’est revendiqué.

## Suite du lot

Depuis le 2 novembre, trois métiers d'Agency Agents sont en qualification dans `coordination/metiers.json` : le cadrage en retient au plus un (champ `metier`), figé dans la mission, affiché sur la carte de lancement et porté au siège WRITER par un agent Paperclip dédié une fois son embauche approuvée, sans accès supplémentaire. Voir `docs/EFFECTIF_AGENTS.md`.

Le premier spécialiste RESEARCH est qualifié pour le benchmark. D’autres spécialistes, la fabrication de supports et l’interface quotidienne restent à construire. LAB-44 reste en cours après ce premier lot ; le catalogue ne signifie pas que toute la bibliothèque Agency Agents est opérationnelle.

LAB-69 a qualifié RESEARCH dans LAB-70 : trois runs réels, QA PASS et activation du catalogue version 2 après réussite. Le spécialiste remplace WRITER sur les nouveaux benchmarks, sans run supplémentaire. [État et procédure](SPECIALISTE_RECHERCHE.md).
