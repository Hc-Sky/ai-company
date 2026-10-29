# Assistant écrit local — premier parcours fonctionnel, 28 octobre 2026

Ce document décrit le premier essai. Depuis le 29 octobre, les nouvelles demandes utilisent le [parcours continu](PARCOURS_CONTINU_PREMIER_LOT.md) : préparation sans recherche documentaire, fiche relue, lien persistant vers la mission et suivi dans le même espace. Le transfert par brouillon navigateur décrit ci-dessous appartient au parcours antérieur ; les anciens fils restent lisibles.

## Essayer

Ouvrir http://127.0.0.1:8012/atelier/assistant ou « Parler à Alex » depuis l’Atelier. Choisir un contexte et créer une conversation. Poser une question ; la réponse, ses références et compteurs sont enregistrés sur ce Mac. Recharger ou revenir au fil permet de le retrouver.

« Préparer une mission à relire » transfère les deux derniers échanges complets et leurs références vers le formulaire existant. L’utilisateur peut adapter le brouillon avant de cliquer sur « Confier à l’équipe ». Ce dernier bouton conserve son comportement existant : création d’une mission et cadrage, puis validation avant production. Le transfert seul ne lance ni mission ni agent.

## Choix du moteur

Ce lot utilise directement `qwen3:4b-instruct` dans Ollama, avec des compteurs de génération disponibles. L’essai antérieur Hermès reste distinct. Sa mémoire native, ses outils et son intégration ne sont pas présentés comme adoptés. Aucun appel de génération cloud, OmniRoute, Graphify ou outil d’action n’est activé par cet assistant.

## Données et contrôle

- SQLite dans `.runtime/assistant/conversations.sqlite`, hors Git ; conversation liée à un contexte immuable.
- Le portail utilise sa session navigateur locale, ses contrôles Host/Origin et son jeton. Il s’agit d’un opérateur sur ce Mac, pas d’une séparation entre utilisateurs d’entreprise.
- Contextes désactivés exclus de la liste et des lectures. Le contexte PY reste désactivé.
- Recherche dans Qdrant après contrôle du manifeste, de la validité, des empreintes et de l’index autorisé. Jusqu’à quatre fragments, avec identifiant, observation, version et lien éventuel.
- Le catalogue et son autorisation sont revérifiés après la génération ; un changement invalide la réponse. Une citation inconnue est refusée. Cela ne vérifie pas automatiquement la justesse de chaque phrase.
- Historique complet conservé à l’écran ; au maximum quatre échanges complets récents sont examinés pour le modèle. Les réponses appuyées sur des documents remplacés ou retirés ne sont pas réinjectées. Les messages utilisateur des tours sans recherche restent disponibles dans cette fenêtre.
- Les demandes explicites de rappel du fil et certaines préférences courtes n’effectuent pas de recherche documentaire ; seuls les messages utilisateur pertinents sont restitués au modèle dans ce cas. Ce routage simple n’est pas une compréhension générale garantie.
- Une génération à la fois, plafond global local de trente demandes par jour civil Europe/Paris, contexte borné et 600 tokens de sortie maximum. Aucun repli cloud ou nouvelle tentative automatique.
- Identifiant de demande dédupliqué ; un ancien identifiant avec un texte différent est refusé. Un redémarrage rend une réponse encore en cours « inconnue » plutôt que la relancer.

Les compteurs portent sur la génération ; les embeddings locaux ne sont pas additionnés. Une mesure absente est inconnue. Les compteurs connus restent conservés si la réponse est rejetée après génération. Ce n’est ni un prix facturé ni un quota d’abonnement.

## Recette et limites

58 tests ciblés assistant/catalogues/portail/bureau réussis, syntaxe des scripts et différences vérifiées. Les tests couvrent notamment déduplication, historique, contexte révoqué, changement documentaire pendant une réponse, citation inconnue, plafond, redémarrage et filtrage de l’historique documentaire.

Essais réels sur des données publiques : questions documentaires LBT, affichage des quatre extraits et dates, compteurs et délais ; conservation après rechargement et redémarrage du service ; ouverture du formulaire de mission prérempli sans soumission. Aucun lancement de spécialiste ni décision métier effectué par cette recette.

Un défaut de rappel a été observé : avec des extraits sans rapport et des réponses précédentes affirmant manquer d’information, le petit modèle ne retrouvait pas AZUR-47. Le rappel du fil utilise désormais les propos utilisateur et évite cette recherche inutile. Un essai corrigé a restitué AZUR-47 et la préférence de trois phrases en 1,14 s. Cela ne constitue pas une évaluation générale de mémoire.

Les essais documentaires ont aussi montré que le modèle peut reformuler des offres au lieu de poser les bonnes questions et reprendre des affirmations commerciales anciennes sans assez de nuance. Les dates des documents sont visibles sous la réponse ; les résultats restent à relire. La simple présence d’une référence ne prouve pas chaque affirmation. Aucun audit SEO complet ou diagnostic fiable de l’entreprise n’est déduit de ce lot.

L’historique ne correspond pas à une mémoire partagée, à un apprentissage permanent ou à une reprise illimitée de longues conversations. Les tarifs/disponibilités doivent être revérifiés. Pas de recherche Internet dans ce chat, pas de voix ni de connecteur Notion. Les corpus et permissions existants restent ceux du laboratoire public/non confidentiel.

La recette de sauvegarde/restauration de cette nouvelle base conversationnelle reste à intégrer et éprouver. L’essai du navigateur ne remplace pas une recette sur téléphone physique. L’interface et le moteur Pixel existants restent accessibles via « Le bureau et les agents ».

## Suite utile

Éprouver la qualité de clarification et de citation sur quelques demandes réelles non confidentielles. Décider ensuite du moteur conversationnel, du routage et de la stratégie de mémoire longue ; qualifier les compteurs et les outils d’Hermès avant adoption. La voix rejoindra ensuite ce même historique.
