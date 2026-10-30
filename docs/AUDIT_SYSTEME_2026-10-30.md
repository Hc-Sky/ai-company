# Audit du système — 30 octobre 2026

Audit en lecture seule des services et des données : aucune mission, aucun modèle, aucune modification de configuration. Suite du [recentrage du 28 octobre](ETAT_DES_LIEUX_ET_RECENTRAGE_2026-10-28.md). Mesuré sur la branche `preparation-mission-seo`, à partir de `52b3a8f` et des modifications locales du même jour.

## Suivi au 30 octobre

Assainissement effectué : A2 et A3 (Python Homebrew, verrou des versions), A4 (`.gitignore`), A5 (test corrigé, `ops/lancer-tests.sh`, 274 tests Python et 20 Node réussis), C3 (source du schéma et tableau) et C6 en partie (`REPRISE_DEVELOPPEMENT.md` fait foi, anciens documents signalés comme historiques). **Restent ouverts :** A1 (FileVault et copie hors machine, à la main de l’utilisateur), aperçu et FigJam du schéma, intégration continue. Dans une copie propre du dépôt, huit tests échouent car ils lisent `.runtime/n8n-chain/token` : à corriger avant toute intégration continue.

## Verdict

**L’architecture est cohérente et le socle de contrôle est solide. Les faiblesses sont autour : exploitation fragile, couches héritées, documentation dispersée, et une chaîne complète jamais éprouvée dans sa version actuelle.** Aucune refonte n’est justifiée. Deux décisions de fond restent ouvertes et conditionnent la suite : où tourne le produit quand plusieurs responsables l’utiliseront, et quel moteur porte la conversation.

## Ce qui est bien construit

- **Séparation des pouvoirs.** Les modèles proposent, un superviseur Python déterministe enchaîne, Paperclip porte les validations humaines. Un document reste une donnée, jamais une autorisation.
- **Isolation des commandes éprouvée.** Lecture limitée au dossier de mission, écriture dans `execution/`, réseau coupé pour les commandes, précontrôle avant chaque étape.
- **Provenance vérifiable.** Empreintes sur les profils Agency Agents, sources et entrées figées, contrôlées à nouveau au lancement.
- **Tiers bien bornés.** Pixel Agents et Agency Agents sont épinglés à une révision, avec un adaptateur court (`interface/src/office.ts`, 103 lignes).
- **Base de code petite.** Environ 3 200 lignes de backend, 3 100 de scripts, 2 800 de tests, 1 800 d’interface hors moteur assemblé.
- **Honnêteté des preuves.** Les documents distinguent configuré, testé et approuvé, et évitent les pourcentages inventés. C’est rare et à conserver.
- **Sauvegarde réellement restaurée**, contrôlée à nouveau ce jour ([recette 019](recettes/restauration-019.json)).

## Constats

### A. À corriger avant de dépendre du système

| # | Constat | Preuve | Conséquence | Correction |
| --- | --- | --- | --- | --- |
| A1 | Disque non chiffré, aucune copie hors machine | `fdesetup` : FileVault désactivé ; `tmutil` : aucune destination | L’archive et sa clé sont sur le même disque. Vol du Mac : secrets et pièces lisibles. Panne : données perdues, seul le code est sur GitHub | Activer FileVault, copier l’archive hors machine, garder la clé ailleurs. Action de l’utilisateur |
| A2 | Python du laboratoire dans le cache de Codex | `pyvenv.cfg` pointe vers `~/.cache/codex-runtimes/…` | Une mise à jour ou une purge de Codex peut empêcher le démarrage des cinq services Python | Recréer le venv sur un Python stable |
| A3 | Versions Python non figées dans Git | `rag/requirements.txt` en plages ; verrou uniquement dans l’archive de sauvegarde | Réinstallation non reproductible | Versionner un fichier de verrouillage |
| A4 | Exclusions de données hors du dépôt | `/projects/missions/` et deux autres dans `.git/info/exclude`, absents de `.gitignore` | Après un nouveau clone et une restauration, un `git add` peut publier des données de mission | Déplacer dans `.gitignore` |
| A5 | Suite complète au rouge, sans intégration continue | 272/273 Python ; `test_dotenv_secret_not_shipped` exige l’absence de `infra/.env`, alors que le fichier existe légitimement et n’est pas suivi | Les recettes annoncent des tests « ciblés » ; personne ne voit l’état global | Vérifier le suivi Git plutôt que l’existence, ajouter une commande unique |

### B. Dette structurelle, à traiter au bon moment

- **B1. Plusieurs sources de vérité sans contrôle croisé.** Une mission vit dans Paperclip (PostgreSQL intégré, port 54329), `.runtime/missions/jobs/*.json`, SQLite pour le dossier, et `projects/missions/<id>-v<n>/` avec son Git. La récupération existe mission par mission ; je n’ai pas trouvé de contrôle global de cohérence. *Proposition : un tableau « qui possède quoi » et un contrôle en lecture seule.*
- **B2. Exécution en série, par modification d’agents partagés.** `max_parallel` vaut 1 et le superviseur modifie temporairement les agents à chaque étape. C’est sûr aujourd’hui, mais une seule mission tourne pour tout le système. Cela bloquera des routines ou plusieurs activités en parallèle (PY, La Belle Table, Sea Toys). *À étudier avant les routines, pas maintenant.*
- **B3. Aucune identité réelle.** Paperclip est en `local_trusted` : son API répond sans authentification, vérifié en lecture. Le portail ouvre une session à toute visite de `/atelier` et les décisions sont portées par `local-board`. Acceptable pour un opérateur, bloquant pour « quelques responsables ».
- **B4. L’assistant ne voit pas le dossier.** Dans un dossier, il ne reçoit ni le corpus ni les apports (`coordination/assistant.py:216-218`). C’est volontaire pour borner l’extraction du besoin, mais on dépose un document puis on discute avec un assistant qui ne l’a pas lu. Il ne répond pas non plus sur l’activité (« où en est ce projet ? »). **C’est le plus grand écart entre le produit et la cible.**
- **B5. Moteur de conversation non décidé.** Le recentrage du 28 octobre demandait ce choix en priorité. L’appel direct à Ollama est en place et Hermès n’est ni retenu ni écarté. Le modèle local et ses 16 Go de RAM limitent la qualité attendue.
- **B6. Cycle de vie des apports incomplet.** Une pièce peut être écartée, pas supprimée. Le registre de retrait (`coordination/retention.py`, `ops/retirer-source.py`) ne mentionne pas les apports. À résoudre avant toute donnée confidentielle.
- **B7. Coût élevé par défaut.** LAB-78 : quatre lancements, 576 120 tokens déclarés, dont 489 088 en cache. Le plafond est contrôlé entre les runs ; il n’y a pas de budget global et le quota restant est inconnu. Trois agents pour toute demande ne passera pas à l’échelle.

### C. Cohérence et clarté

- **C1. Trois services hérités toujours actifs.** RAG 8008, campagne 8010 et benchmark 8011 servent des workflows n8n désactivés, des recettes et des contrôles. L’assistant appelle `rag.catalogues` directement. Ils sont absents du schéma et de `CLAUDE.md`. *À sortir du démarrage par défaut, après vérification des scripts qui en dépendent.*
- **C2. n8n est aujourd’hui une minuterie.** Un seul workflow actif sur huit : chaque minute, `POST /tick`. Toute la logique est en Python. Ce n’est pas une erreur si n8n doit porter les futures routines, mais « coordination » surévalue son rôle actuel. Cinq erreurs datées du 22 octobre n’ont pas été analysées.
- **C3. Schéma incomplet.** Il indique « PostgreSQL : n8n » et omet le PostgreSQL de Paperclip, qui contient les données de référence, ainsi que les services hérités.
- **C4. Interface morcelée.** `/atelier`, `/atelier/assistant` et `/atelier/bibliotheque` sont réels. `/atelier/conception` est scénarisé, enregistré dans le navigateur, mais lié depuis le vrai portail, avec son propre moteur assemblé. `interface/prototype/` n’est pas servi par le portail. Le cockpit de pilotage visé par le cap produit n’existe pas.
- **C5. Modules enchevêtrés.** `assistant`, `workspaces`, `professions` et `context_inputs` se référencent par imports différés. `portal.py` regroupe une trentaine de routes dans le même processus que le superviseur. Le code est très dense (dans `library.js`, 84 lignes sur 303 dépassent 160 caractères). Pas urgent : à assainir uniquement dans les fichiers touchés.
- **C6. Documentation trop dispersée.** 51 documents et 324 Ko dans `docs/`, plus 68 Ko à la racine. Le `README` s’intitule encore « Kit de démarrage ». Quatre ordres de priorité coexistent : feuille de route, cap produit, recentrage, reprise. L’en-tête de la feuille de route annonce encore comme prochain le dépôt ZIP, déjà livré. `ETAT_DEPLOIEMENT.md` date du 26 octobre.
- **C7. Résidus.** LAB-86 (arrêtée, à revoir) et LAB-54 (en attente de lancement). Collections Qdrant `demo_company_public_*` et `py_reference_001` alors que le contexte PY est désactivé. Agents CEO et « Atelier local Ollama » hors du parcours de mission.

## Ce qui m’inquiète le plus

La chaîne assistant → dossier → apports → profil SEO → Codex → QA n’a jamais tourné en réel dans cette version. Ses composants sont testés, mais la suite Python s’exécute en moins de deux secondes, avec des substituts pour l’essentiel. Le 28 octobre, la priorité était de geler le visuel et de qualifier une mission ; ont suivi la bibliothèque et le graphe, utiles mais sans preuve d’usage. Une mission réelle apprendra plus qu’un nouveau lot d’interface, à condition qu’elle réponde à un vrai besoin.

## Ordre recommandé

1. **Assainissement court, sans nouvelle fonctionnalité :** A1 à A5, plus une seule page d’état et de priorités (C6) et un schéma corrigé (C3).
2. **Mission SEO réelle**, selon les [critères fixés](CRITERES_MISSION_SEO_LBT_2026-10-30.md), avec de vraies sources.
3. **Assistant relié au dossier et à l’activité (B4, B5)**, selon ce que la mission aura montré, puis rendu structuré.
4. **Simplification :** services hérités (C1), prototypes (C4), contrôle de cohérence (B1).
5. **Avant plusieurs utilisateurs ou des données confidentielles :** hébergement, identité (B3), suppression réelle (B6), exécution parallèle (B2).

## Limites de cet audit

Non vérifiés : reproductibilité de l’assemblage de l’interface, parcours dans le navigateur, taux de couverture des tests, exposition de Paperclip à des requêtes venues du navigateur, qualité réelle des réponses du modèle local. Le code a été parcouru de façon ciblée, pas relu ligne à ligne. Les recommandations B et C restent à confronter aux réponses de l’utilisateur sur la cible.
