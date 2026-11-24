# L’Atelier — interface quotidienne, LAB-74

> **Parcours décrits ici antérieurs à la remise en ordre du 30 octobre 2026.** État actuel de l’interface : [AUDIT_INTERFACE_2026-10-30.md](archives/AUDIT_INTERFACE_2026-10-30.md).

Accès local : [ouvrir L’Atelier](http://127.0.0.1:8012/atelier). Le double-clic sur `Lancer le laboratoire.command` démarre les services puis ouvre cette adresse. Paperclip reste accessible depuis l’interface pour les opérations avancées.

## Bureau connecté — mise à jour du 26 octobre

Le portail accueille désormais le [bureau Pixel Agents](BUREAU_PIXEL_AGENTS.md) : personnages animés liés aux agents natifs, missions et décisions dans le panneau latéral, passages de relais et relecture des étapes réelles. « Nouvelle mission » ouvre le compositeur ; les questions et validations restent celles du parcours existant.

## Utilisation

1. Décrire le résultat attendu dans « Nouvelle mission », avec les liens publics utiles. Le contexte est facultatif ; l’équipe le demande si nécessaire.
2. Retrouver la demande dans « Vos missions ». Le dépôt affiche son identifiant uniquement après confirmation de Paperclip ; un dépôt répété avec le même identifiant ne crée pas une deuxième tâche.
3. Répondre aux questions affichées dans la mission. Les choix de contexte et réponses écrites sont les interactions natives Paperclip ; le superviseur les reprend automatiquement.
4. Lire le cadrage et cliquer sur « Lancer la mission » si le périmètre convient. La production et le contrôle restent séparés de cette décision.
5. Lire le résultat, son contrôle et la consommation déclarée. « Valider le résultat » enregistre une seconde décision native, distincte du lancement.
6. Pour une modification, choisir « Revoir le cadrage » ou « À retravailler ». Le formulaire « Adapter la demande » reprend le texte et les précisions antérieures ; son envoi prépare une nouvelle version, sans réutiliser les anciennes validations.

L’ordonnanceur existant passe environ chaque minute. Une réponse enregistrée peut donc précéder le début de l’étape suivante. L’interface affiche cet état intermédiaire et ne prétend pas qu’un agent a déjà démarré.

## Missions, équipe et documents

Les tâches proviennent de la boîte de réception des missions réutilisables. Les essais explicitement identifiés sont masqués par défaut ; « Inclure les essais techniques » permet de les consulter. Les tâches du projet de feuille de route restent dans Paperclip.

Les équipes suivent le catalogue actuel : CMO → RESEARCH → QA pour les nouveaux benchmarks ; CMO → WRITER → QA pour analyse et contenu. Les missions historiques affichent les rôles effectivement enregistrés. Le catalogue expose aussi les capacités prévues sans les présenter comme disponibles.

Les six cartes agents montrent leurs identités natives. L’indicateur « En mission » dépend d’un run natif en cours ou en file, jamais d’une animation de démonstration. Les étapes de mission sont libellées « Activité enregistrée » ; une équipe prévue ne prouve pas que tous ses membres ont travaillé.

Le cadrage, le livrable et le contrôle sont lus dans les fichiers existants de la version. Le résultat est distingué du brouillon par l’empreinte du rapport contrôlé. Les faits, réserves et références restent ceux du document produit ; la mise en forme n’ajoute aucune approbation commerciale.

## Architecture et limites

L’interface est servie par le service de missions existant sur la boucle locale, port 8012. Aucun nouveau service, base métier, abonnement ou paquet navigateur ajouté. HTML, CSS et JavaScript sont locaux ; les contenus sont rendus avec des nœuds texte, sans interpréter du HTML fourni par une mission. L’actualisation périodique lit les états, sans lancer de modèle.

Les écritures exigent une session locale, un cookie HttpOnly/SameSite strict, un jeton de page et une origine concordante. La publication dans une iframe est refusée. Aucun jeton n8n, secret d’adaptateur ou chemin de fichier arbitraire n’est fourni au navigateur. Les décisions sont limitées à la mission de cette boîte, à sa version et sa carte en attente ; les empreintes de cadrage et de résultat sont vérifiées avant acceptation. Le résultat natif de l’action est relu avant d’annoncer son enregistrement.

Cette session protège le parcours navigateur contre les actions provenant d’autres sites ; elle n’installe pas d’identité multi-utilisateurs et ne protège pas contre un programme local de confiance agissant comme le board. Le laboratoire conserve ses limites sur les données confidentielles et les accès privés.

Une réception incertaine n’est pas automatiquement repostée. Une perte de connexion ou une session expirée affiche le dernier état connu et arrête l’animation d’activité. Après redémarrage du service, recharger la page renouvelle la session. Le texte non envoyé reste en mémoire dans la page, sans copie de brouillon dans un stockage navigateur persistant.

Le dialogue actuel utilise des demandes et questions ciblées, avec les bornes du moteur existant. Le bureau animé est désormais livré dans le périmètre décrit ci-dessus. Messagerie libre, fichiers joints, intégrations privées et reprise opérateur des incidents restent des travaux ultérieurs. Les demandes de recrutement restent dans les approbations natives Paperclip. La modification d’une mission active est refusée ; les états interrompus nécessitant une revue ne sont pas relancés depuis ce portail.

## Vérifications

[Recette LAB-75 et témoin LAB-77](recettes/interface-074.json) : dépôt depuis le navigateur, question de contexte, réponse écrite, deux runs CMO, cadrage prêt puis rejet depuis l’interface ; aucune production lancée. Une question de contexte redondante a révélé une omission dans la transmission des réponses : correctif testé, présence du choix dans le prompt du recadrage réel vérifiée. Une valeur d’usage absente affichait initialement undefined/NaN ; elle est maintenant omise et testée.

LAB-77 a repris le rapport et le QA de LAB-70 pour vérifier l’acceptation finale et la clôture automatique sans appel modèle. Ce témoin est explicitement technique ; il ne représente pas une nouvelle production ou une approbation métier. Le résultat validé par l’utilisateur dans LAB-56 a également été consulté dans l’interface.

179 tests ciblés passent, dont 15 nouveaux cas navigateur/API et de transmission du contexte. Acceptation de lancement et refus d’empreintes périmées/modifiées testés localement ; le formulaire de révision a été contrôlé visuellement et son endpoint testé sur témoins, sans soumettre une nouvelle version génératrice de coûts dans le navigateur. La variante étroite du navigateur intégré a été inspectée ; les autres moteurs et toutes les tailles d’écran ne sont pas certifiés.

La sauvegarde inclut désormais `interface/` et les reçus de dépôt dans l’état des missions. Les sessions navigateur restent éphémères.

La capture chiffrée et la restauration de données [RESTORE-018](recettes/restauration-018.json) réussissent avec le portail : dix états de mission, six agents en pause, cinq collections et seize historiques Git. Les fichiers d’interface sont inclus dans le manifeste vérifié. Aucun runtime applicatif ni modèle n’a été lancé dans la copie restaurée ; cette capture précède la clôture de LAB-74.


## 27 octobre — lecture des analyses et benchmarks

Premier lot ergonomique : vue de lecture agrandie, sommaire navigable issu des titres réels, liens HTTP/HTTPS cliquables, tableaux contrastés et export CSV par tableau. Les champs CSV susceptibles d’être interprétés comme une formule sont préfixés comme texte. Téléchargement du document Markdown et impression via le navigateur (enregistrement PDF selon le navigateur). La feuille d’impression masque le bureau et les commandes. Aucun contenu du livrable n’est réécrit ni présenté comme une nouvelle synthèse.

Vérification : syntaxe JavaScript et 16 tests du portail réussis ; LAB-78 ouverte dans le navigateur, vue agrandie et sommaire contrôlés visuellement. L’export PDF final et l’ouverture du CSV dans un tableur restent à vérifier. Aucun run modèle ou décision métier.

Suite choisie : résultats d’analyse structurés dès le cadrage, prénoms et fiches des agents, assistant principal permettant d’interpeller un spécialiste dans la même mission. Premier connecteur prévu : Notion, recherche dans un espace choisi et préparation de pages. Ces fonctions ne sont pas livrées par ce premier lot de lecture.


27 octobre — refonte du [studio interactif](archives/STUDIO_INTERACTIF.md) : vue CSS en volume avec accès aux agents et dossiers, Pixel Agents conservé, recherche rapide, panneau de mission à la demande, prénoms de présentation et résultat prioritaire. 26 tests portail/bureau passent ; navigation sur missions réelles vérifiée sans soumission. Échanges libres et Notion restent ouverts.
