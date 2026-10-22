# Retrait des sources et copies conservées — suite LAB-42

Le retrait documentaire est désormais une opération explicite en deux temps : aperçu, puis application opérateur en maintenance. Aucun nettoyage périodique ni effacement de données métier n'est activé. La durée de validité de 30 jours des sources contrôle leur révision ; ce n'est pas une durée de conservation ou de suppression.

## Ce que le retrait fait

Le registre `withdrawn_sources` de la configuration conserve le contexte, l'identifiant du document, son empreinte au retrait, la date et l'identifiant du plan. Un retrait s'applique à cet identifiant dans ce contexte, y compris à une nouvelle version du même document. Un autre contexte n'est pas retiré implicitement.

Le superviseur refuse les nouvelles recherches, les étapes et validations encore ouvertes qui nécessitent ce document. Avec le catalogue courant encore composé de cette source, son utilisation est bloquée jusqu'à révision. Pour reprendre avec les autres documents, préparer une nouvelle version du catalogue qui exclut la source retirée, puis un nouveau cadrage. Les résultats déjà approuvés restent des archives historiques ; le registre n'est pas une réécriture de leur contenu.

Il n'existe pas de commande de réautorisation silencieuse : le registre doit rester présent lors d'une révision. Toute remise à disposition future demande une décision opérateur spécifique et une nouvelle qualification. Une personne administrant les fichiers de contrôle reste une personne de confiance ; le registre n'est pas une protection contre un administrateur qui le retire.

## Usage opérateur

Prévisualiser sans modifier le catalogue ni les fichiers :

```sh
.runtime/rag-venv/bin/python ops/retirer-source.py --context laboratoire --doc-id IDENTIFIANT_DOCUMENT
```

Le résultat indique le chemin du plan privé et les copies connues. Le plan inclut les empreintes de la configuration et de l'inventaire : un changement entre aperçu et application impose une nouvelle prévisualisation.

Après examen du plan et décision explicite de retirer cette source :

```sh
.runtime/rag-venv/bin/python ops/gerer-laboratoire.py maintenance
.runtime/rag-venv/bin/python ops/retirer-source.py --apply CHEMIN_DU_PLAN_PRIVE
```

L'application refuse les missions actives, agents non arrêtés ou exécutions en cours. Elle conserve les verrous d'accès aux agents et au dépôt des missions. L'écriture de configuration est atomique ; une répétition du même plan après succès ne multiplie pas les retraits. Le retrait ne supprime aucun fichier ni index. Conserver la maintenance pendant la préparation du nouveau catalogue ; le [lanceur](EXPLOITATION_LOCALE.md) vérifie ensuite les services et signale un catalogue encore inutilisable.

## Politique actuelle de conservation

| Copie | Traitement actuel | Ce qui manque avant effacement complet |
|---|---|---|
| Source du catalogue | Conservée ; usage futur bloqué au retrait | Décision et procédure d'effacement des originaux. |
| Index Qdrant | Collection déclarée dans le plan, conservée ; accès par le superviseur refusé | Retrait des anciens index et de leurs snapshots ; l'accès direct opérateur reste possible. |
| Copies sources des missions | Repérées par identifiant et empreinte | Revue des espaces et de leurs versions. |
| Livrables et commentaires | Contenu dérivé à examiner ; pas de réécriture automatique | Repérage des extraits, contrôle des références et validation des modifications. |
| Historique Git et bundles | Conservés pour preuve et reprise | Politique propre à la réécriture/suppression de l'historique et aux sauvegardes associées. |
| Journaux Paperclip/n8n, anciennes sessions | Copies possibles signalées ; contenu non parcouru par l'inventaire | Périmètre, durée de conservation et procédure de purge éprouvés. |
| Sauvegardes chiffrées | Liste des archives à examiner ; aucun déchiffrement ni effacement par l'inventaire | Gestion de la rétention des paquets et des copies hors machine. |
| Copies externes/fournisseur du modèle | Hors contrôle de cet inventaire | Procédure adaptée au fournisseur et aux accès concernés. |

L'inventaire lit les manifestes gérés et vérifie les copies sources ; il ne recherche pas arbitrairement dans tous les fichiers du Mac. Un document ayant le même identifiant mais une autre empreinte est signalé comme référence incertaine, sans présumer son contexte. Il ne garantit donc pas la découverte de toutes les copies d'un contenu.

Aucune durée de purge automatique n'a été choisie. Les archives historiques ne doivent jamais être présentées comme effacées simplement parce que les nouvelles recherches refusent le document. Les données confidentielles restent exclues.

## Sauvegarde et restauration

La configuration avec le registre et les plans privés dans `.runtime/missions/withdrawal-plans/` entrent dans la sauvegarde existante. Les restaurations de recette ne démarrent pas les applications copiées.

Une archive ancienne, créée avant un retrait, ne peut pas connaître ce retrait. Avant une remise en service depuis cette archive, il faut rapprocher sa configuration du registre actuel et conserver les retraits postérieurs à l'archive. La préparation hors ligne est maintenant éprouvée : voir [LAB-51](RECONCILIATION_RESTAURATION.md). La remise en service complète des applications restaurées reste à qualifier. Il ne faut pas remplacer le registre actuel par celui d'un ancien paquet. Cette limite fait partie du travail restant de LAB-42.

## Preuves

[retrait-source-042.json](recettes/retrait-source-042.json) conserve la recette réelle : recherche initialement autorisée, aperçu retrouvant original et copie de mission, retrait sans effacement, refus de l'ancien job, répétition sans doublon, refus de réintroduction sous une autre collection et nouvelle version ne gardant que la source autorisée. Les témoins et index de recette ont été supprimés après le test ; aucune source métier ni configuration active n'a été retirée.

Un aperçu réel sur LAB-CAPACITES a été produit, avec configuration inchangée et aucun retrait appliqué. Les 98 tests ciblés passent, dont les cas de plan modifié, changement de configuration, copie ajoutée après aperçu, lien symbolique, contexte distinct et nouvelle empreinte d'un document retiré. Aucun appel à un modèle de génération n'a été effectué pour cette sous-étape ; seuls les embeddings locaux ont servi à la recette Qdrant.

LAB-42 reste en cours : retrait des usages futurs éprouvé ; effacement physique exhaustif, restauration d'anciens états avec réconciliation et autres voies de lecture encore à qualifier.

Le retrait reste possible si le document original a déjà disparu, a été modifié ou appartient à un contexte désactivé : l’identité est prise dans le manifeste approuvé, et l’écart du fichier est signalé. Cela n’active pas le contexte et ne valide pas le nouveau contenu. Un manifeste lui-même modifié ou absent exige une revue opérateur.

La sauvegarde [RESTORE-006](recettes/restauration-006.json) a été restaurée avec succès après cette évolution : quatre collections, 76 fragments et huit historiques Git vérifiés. Les services sont prêts, la maintenance est levée et les agents sont en pause. Le registre actif est encore vide : aucun retrait métier n’a été appliqué. La recette de retrait utilise un registre témoin distinct.
