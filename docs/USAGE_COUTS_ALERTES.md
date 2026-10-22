# Usage, coûts et alertes — LAB-43

## Ce qui est disponible

Les prochaines étapes des missions réutilisables publient un suivi dans les commentaires de leur mission Paperclip après chaque lancement agent : nombre de lancements ou réservations, tokens d’entrée et de sortie déclarés par Paperclip/Codex, tokens d’entrée en cache connus, durée cumulée connue et état des mesures. Un lancement agent peut contenir plusieurs appels internes au modèle. Ce compteur n’est donc pas le nombre exact de requêtes au fournisseur.

Les compteurs de cache sont déjà compris dans les tokens d’entrée et ne sont jamais additionnés une seconde fois. Le coût est indiqué **non chiffré**, et le quota restant du compte **inconnu**. Sous abonnement ne signifie pas coût nul. Les tokens déclarés ne permettent pas de déduire un pourcentage d’abonnement restant. Ce périmètre n’inclut pas ce chat de développement, les autres chats, les campagnes historiques, l’atelier Ollama ou les intégrations futures.

## Plafonds applicables aux prochaines étapes

La politique de départ est conservée dans `coordination/usage-policy.json`, puis figée dans l’état privé de chaque version au premier lancement protégé :

| Contrôle | Valeur | Comportement |
|---|---|---|
| Lancements agents | 5 maximum par version | Cadrage, production, QA, puis au plus une correction et un second QA ; une sixième réservation est refusée. |
| Tokens déclarés cumulés | 1 000 000 par version | Si le total connu atteint ce seuil, l’étape suivante est refusée. |
| Alerte anticipée | 80 % de l’un des seuils | Commentaire WARNING dans la mission après le lancement. |
| Compteurs manquants ou lancement incertain | Arrêt avant l’étape suivante | Commentaire STOP_NEXT_STAGE et revue opérateur ; aucune reprise automatique. |

Le seuil de tokens est un contrôle **entre les lancements**, pas une limite stricte pendant le run : un run en cours peut le dépasser. Il ne s’agit pas d’un plafond monétaire ni d’un quota global quotidien. La limite existante de temps du run reste distincte. Une nouvelle description crée une nouvelle version de mission avec ses propres compteurs ; les appels antérieurs restent dans l’historique, ils ne doivent pas être présentés comme effacés ou gratuits.

Une réservation est enregistrée avant de lancer l’agent. Un redémarrage après un lancement incertain ne réessaie pas le modèle. Le superviseur conserve aussi ses contrôles actuels : un seul parcours actif et pas de rejeu automatique. Les messages identiques sont dédupliqués en fonctionnement normal ; un arrêt entre l’envoi du commentaire et son enregistrement peut répéter une notification, jamais autoriser un nouveau lancement.

Une alerte STOP_NEXT_STAGE après le dernier run ne signifie pas que le résultat est faux : elle bloque un éventuel appel supplémentaire. Les validations documentaire et humaine restent distinctes. Une panne de publication de l’alerte entraîne l’arrêt contrôlé du worker, pas une poursuite silencieuse.

## Lire l’état actuel

Le [ticket LAB-43](http://127.0.0.1:3100/LAB/issues/LAB-43) contient le rapport constaté et les deux alertes témoins clairement étiquetées **RECETTE TECHNIQUE**. Les alertes futures du parcours réutilisable apparaissent dans leur propre mission.

Rapport local en lecture seule, sans appel modèle :

```sh
.runtime/rag-venv/bin/python ops/rapport-usage-missions.py
```

Les deux missions historiques restent inchangées : LAB-34 a 584 023 tokens déclarés connus (486 016 d’entrée en cache compris dans l’entrée), trois runs et 155,07 secondes cumulées. LAB-38 a un run annulé dont les tokens ne sont pas disponibles : un total connu de zéro n’est **pas** une consommation réelle nulle. Aucune décision humaine existante n’a été remise en cause et aucun appel ancien relancé.

## Recette et limites

[La recette usage](recettes/usage-043.json) éprouve le seuil à 80 %, le blocage à 100 %, le maximum de cinq lancements, la réservation persistante après redémarrage, les mesures manquantes et la réception de deux vrais commentaires Paperclip. Les valeurs de test sont **simulées** ; aucune génération n’a été nécessaire. Les 116 tests ciblés passent, y compris le refus dans le worker avant l’appel de son lanceur. L’exécution complète d’une nouvelle mission sous ces protections reste à observer à la prochaine mission autorisée.

Rejouer sans notification, ou publier les deux alertes témoins uniquement dans LAB-43 :

```sh
.runtime/rag-venv/bin/python ops/tester-usage-missions.py
.runtime/rag-venv/bin/python ops/tester-usage-missions.py --publish
```

Les mesures proviennent de l’état persistant du superviseur et des compteurs fournis par les runs ; une mesure absente reste inconnue. Pas de tarification, facturation ni engagement de fiabilité déduit des tests. Le protocole comparatif de délais et de fiabilité, les alertes globales entre missions et une vue quotidienne consolidée restent à compléter dans LAB-43 ou l’interface suivante.

La sauvegarde [RESTORE-010](recettes/restauration-010.json) a été restaurée avec succès après cette évolution : quatre collections, 76 fragments et huit historiques Git. Services prêts après levée de la maintenance ; agents en pause.
