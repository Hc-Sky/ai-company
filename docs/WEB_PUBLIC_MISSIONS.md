# Liens publics et recherche Internet dans les missions

## Fonctionnement quotidien

L’utilisateur écrit sa demande et colle ses liens dans la description ou dans une réponse au bloc de questions. Pour les formats pris en charge, le superviseur récupère les sources avant le cadrage ou le recadrage. Aucun export, ajout manuel au manifeste, changement de configuration ou appel à ce chat de développement n’est nécessaire.

Les documents sont enregistrés dans `sources-web/`, avec URL demandée/finale, date, méthode, empreinte et indication de troncature. `web-sources-manifest.json` les décrit. Les fichiers et images sont contrôlés avant les étapes et validations. Ils complètent les sources du contexte sans modifier son catalogue global et sans indexation Qdrant supplémentaire. Le cadrage peut sélectionner leurs identifiants WEB-…. Les réponses utilisateur restent attachées à la même mission/version.

Le moteur Codex du parcours réutilisable dispose aussi de la recherche web native en mode live. Il doit l’utiliser lorsque la demande a besoin d’informations publiques récentes ou de preuves externes, citer les URL et enregistrer celles utilisées dans un fichier de références propre à l’étape. Le superviseur en conserve ensuite des copies locales lorsqu’elles sont accessibles. Une recherche n’est pas déclenchée systématiquement pour les missions qui n’en ont pas besoin. L’atelier texte Ollama et les anciennes chaînes de démonstration ne sont pas modifiés par cette évolution.

La production reste soumise à la validation humaine du cadrage. L’accès aux sources n’autorise aucun envoi, formulaire, achat, contact ou publication. Les recherches sont distinctes du réseau des commandes, qui reste désactivé. Voir la [documentation officielle OpenAI](https://learn.chatgpt.com/docs/web-search).

## Formats qualifiés et limites

| Cas | Comportement actuel |
|---|---|
| Page publique HTTPS avec HTML statique ou texte | Extraction du texte sans exécuter les scripts. |
| Paquet de page `__bundler`, comme les deux liens D4 de La Belle Table | Décodage du template et récupération d’au plus quatre images embarquées par page. |
| Images embarquées | PNG/JPEG/WebP non compressées, 3 Mo maximum chacune. Il s’agit des fichiers images, pas de captures du rendu interactif. |
| Page exigeant une connexion, page de contrôle d’accès, document privé | Refus explicite ; aucun cookie, identifiant ou contournement. |
| Application JavaScript sans texte statique exploitable, PDF et autres formats | Blocage explicite dans la mission ; rendu navigateur général et autres extracteurs à ajouter. |
| Image distante ordinaire, police, SVG ou ressource compressée du paquet | Pas de téléchargement d’asset dans cette première version. |

Le texte HTML extrait peut différer du texte rendu par une application dynamique : les scripts, formulaires, styles, animations et performances ne sont ni exécutés ni certifiés. Un extrait est limité à 60 000 caractères et sa troncature est signalée. L’outil n’invente pas une analyse visuelle.

Limites techniques : quatre pages acquises au total par version, réponse de 16 Mo maximum, 50 secondes par lot d’acquisition, redirections limitées et chaque destination revérifiée. Les connexions HTTPS vont vers une adresse publique résolue et épinglée, avec validation TLS du nom de domaine ; adresses locales/privées refusées, pas de proxy ou de session héritée. Un téléchargement déjà réussi est réutilisé avec contrôle d’empreinte. Un essai interrompu ou échoué n’est pas relancé en boucle.

Le prompt demande au plus trois recherches ciblées et quatre consultations natives, mais ce sont **des consignes**, pas une limite technique du fournisseur. Les limites effectivement imposées restent le délai de l’agent (180 secondes configurées), le nombre de lancements et les contrôles de tokens entre runs de LAB-43. Le seuil de tokens peut être dépassé par un run en cours ; coût monétaire et quota compte restent inconnus.

Les recherches natives sont réalisées par le service OpenAI et ne passent pas par le filtre HTTPS du collecteur local. Elles peuvent donc consulter des pages supplémentaires au-delà des quatre copies acquises. Ne jamais y transmettre des données internes ou des secrets. Cette exigence est une instruction aux agents, pas un filtre technique de contenu ; les données confidentielles restent exclues tant que LAB-42 n’est pas qualifié.

Une source inaccessible entraîne `SOURCE_UNAVAILABLE`, un commentaire explicite et aucun nouvel appel modèle. L’utilisateur peut corriger le lien dans sa demande ; un changement de demande prépare un nouveau cadrage. La reprise technique après interruption d’un worker suit encore les procédures du laboratoire : l’autonomie en cas de panne n’est pas déduite de cette recette normale.

## Preuve réelle

[LAB-60](http://127.0.0.1:3100/LAB/issues/LAB-60), version 2, est allé automatiquement de la demande au cadrage à valider : deux liens D4 acquis, huit images embarquées conservées, une recherche native et une ouverture de page officielle observées dans les événements du run. La référence trouvée a aussi été acquise automatiquement : trois pages locales au total. Aucun import opérateur, édition d’état du job ou réponse fictive n’a été nécessaire dans cette version réussie. Une seule exécution CMO, 383 100 tokens déclarés, coût non chiffré ; aucune production lancée.

La version 1 s’était arrêtée avant modèle : l’API de liste Paperclip avait abrégé la description à 1 200 caractères. Le superviseur récupère maintenant la fiche complète lorsque `descriptionTruncated` est présent. Un test de régression couvre ce défaut. La version 2 a été créée par le parcours normal après cette correction, sans réécriture de l’état de mission.

[La preuve](recettes/web-autonomie-059.json) conserve les compteurs, identifiants d’événements et limites. Les 146 tests ciblés passent. Les douze essais système de l’isolation des commandes repassent également, réseau des commandes toujours coupé. Le test de cache réouvre les mêmes sources sans téléchargement ni changement du job. Les cas de page protégée, lien local, compteur de pages, source modifiée et acquisition interrompue sont couverts par les tests.

LAB-59 reste en cours pour le parcours d’acquisition plus large : rendu navigateur général, autres formats, reprise d’incidents sans opérateur et qualification de l’usage visuel. Le parcours normal est autonome pour le périmètre démontré ; il ne constitue pas une autonomie universelle sur tous les sites.

La sauvegarde [RESTORE-013](recettes/restauration-013.json) a été restaurée avec succès : cinq missions, cinq collections, 145 fragments et douze historiques Git. Après cette sauvegarde, LAB-60 a été clôturé comme recette technique sans accepter sa confirmation ni lancer de production, afin de libérer la file. Son historique et ses preuves restent consultables. LAB-56 reste une mission métier séparée, en attente de validation du cadrage.
