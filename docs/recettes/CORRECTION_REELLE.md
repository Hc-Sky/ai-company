# Recette de rejet et de correction — LAB-CORRECTION-001

Le test utilise une copie du lot LAB-22 approuvé. Il ne produit pas une nouvelle campagne et n’autorise aucune publication des textes dérivés. Les lots approuvés LAB-14 et LAB-22 sont comparés à leurs empreintes avant et après la recette.

## Critères de réussite

- Le QA détecte réellement le défaut éditorial ajouté à la copie et renvoie NEEDS_REVISION.
- Le Writer corrige le fichier concerné sans élargir les faits ni modifier les lots approuvés.
- Le QA relit la version corrigée, ne modifie pas les textes et rend PASS seulement si les défauts ont été levés.
- Un second rejet n’entraîne aucune nouvelle correction automatique. Les agents et leurs réglages sont restaurés ; aucune publication.

Le défaut contrôlé est une accroche excessive, répétitive, avec majuscules et émoticônes, incompatible avec la charte professionnelle et concise. L’injection ne supprime pas les sources et n’invente aucun fait commercial. Une copie du lot approuvé est conservée séparément du fichier endommagé.

## Incident de préparation et arrêt observé

Le premier QA a relevé le défaut de ton, mais aussi un défaut dans la préparation du test : le plan conservait l’identifiant, les chemins et les livrables individuels de la campagne source. Le Writer a supprimé le défaut de ton et corrigé les références relevant de son propre fichier. Il a laissé le plan intact et signalé le point restant, conformément à son périmètre.

La première relecture QA a maintenu NEEDS_REVISION sur ce seul point de cadrage. Le superviseur s’est arrêté en REVIEW_REQUIRED, sans lancer une deuxième correction. Il n’a pas transformé la réussite technique des processus en validation du contenu.

Une intervention opérateur distincte a ensuite normalisé les références du plan de test, avec conservation du plan et du verdict précédents. La relecture a confirmé les trois brouillons PASS mais a encore relevé un calendrier annonçant les anciens quatre livrables Writer. Cette référence avait été manquée par le superviseur. Le calendrier a été aligné après relecture intégrale du plan, puis une dernière vérification QA a été autorisée. Aucun angle, fait ou texte corrigé n’a été modifié pendant ces réparations du cadrage. Le résultat définitif et les identifiants des cinq runs sont dans `correction-reelle-001.json` ; l’absence d’un statut PASS_REJECTION_CORRECTION signifie que la recette n’est pas validée.

Le test utilise donc trois runs prévus, puis deux revues supplémentaires dues aux erreurs de préparation, sans deuxième run de rédaction ni relance CMO. Aucun montant monétaire n’est déduit de ce décompte. La préparation du script a été corrigée pour adapter les références du plan, le calendrier et le préambule avant toute future injection. Le script refuse une nouvelle initialisation si les preuves existent déjà ; le script de réparation autorise seulement les deux transitions opérateur précises documentées ici et refuse de les répéter.

## Preuves

Les livrables sont dans `projects/campaign-demo/recette-correction-001/` : lot source, lot corrigé, plan, rapports QA, verdict initial, verdict avant réparation du cas de test et rapport de correction Writer. Le fichier `correction-reelle-001.json` donne les empreintes, statuts, consommations déclarées par Paperclip et traces Phoenix. Les conversations internes Codex ne sont pas copiées dans Phoenix.

Une réussite de cette recette démontre ce parcours de correction précis, pas la capacité à traiter tous les rejets métier. Le défaut de préparation et son traitement restent visibles dans les preuves ; les premiers verdicts ne sont pas remplacés par le verdict final.
