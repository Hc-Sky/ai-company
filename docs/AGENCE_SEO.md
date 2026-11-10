# Agence SEO de La Belle Table

Décisions de l'utilisateur du 10 novembre 2026. **Lot 1 construit le même jour** (chaîne de création, aperçu, validation) : `coordination/agence_seo.py`, `coordination/agence_superviseur.py`, `coordination/apercu_site.py`, `ops/executer-agence.py`, onglet « Agence » du Cerveau SEO.

Les décisions de l'utilisateur :
- **Tout est autonome, comme noctua.** Chaque dimanche, les missions se lancent seules : analyse des statistiques, veille, planning de la semaine, puis création des contenus.
- **L'utilisateur valide ou refuse seulement le résultat**, sur un aperçu réel dans l'Atelier.
- **Une agence d'agents Paperclip**, avec le cerveau SEO comme seule source de données.
- **La publication automatique viendra plus tard** : une PR avec une CI/CD stricte, qui attend la validation. Elle dépend de l'hébergeur.

## Le modèle noctua, transposé

noctua gère un compte Instagram ; l'agence gère le site. Les agents ne s'appellent jamais entre eux : chaque échange est une tâche Paperclip adressée à un agent. Le superviseur (du code, sans modèle) crée les tâches, prépare les données, contrôle les réponses et enchaîne les étapes.

| noctua | Agence SEO | Qui |
|---|---|---|
| `agent_analyste`, dimanche 19 h | **Analyste** : Search Console et GA4, détecteurs, mesures J+7, J+14 et J+21 des pages publiées → rapport | Les chiffres viennent du superviseur, sans modèle ; l'agent rédige le rapport |
| `agent_veille`, dimanche soir | **Veille** : concurrents classés et sujets publics, en lecture seule, retenue d'une semaine sur l'autre → rapport de veille | Agent RESEARCH, déjà en poste |
| `orchestrateur_marketing` | **Nina, stratège SEO** : choisit les sujets de la semaine et fige un brief par page (intention, mot-clé, liens, longueur, bouton) | Agent SEO, profil `marketing-seo-specialist` |
| `agent_redacteur` | **Rédacteur** : écrit la page (H1, title, description, chapô, textes du gabarit, questions) | Agent du métier « Contenus » |
| `agent_relecteur` | **Relecteur** : confronte la page au cerveau (promesses, chiffres, maillage, cannibalisation) et la renvoie en correction (2 fois au plus) | Agent QA |
| `agent_visuel` | Plus tard (photos réelles absentes) | — |
| file de validation | **À valider** : la page rendue par le vrai site, ses contrôles, Valider ou Refuser avec un motif | Vous |
| `agent_erreurs` | Un refus propose une leçon, qui n'entre en vigueur qu'après votre validation | `coordination/lessons.py`, déjà en place |
| `agent_publication` | **Publication** : branche, PR, CI stricte, fusion après validation, déploiement, retour arrière | Superviseur. **Lot ultérieur** |

**Construction de la page** : c'est le superviseur, pas un agent. Il ajoute la page au plan, construit le site Astro (1,3 s) et sert l'aperçu. Aucun agent n'a accès au dépôt du site, à GitHub ni au réseau de ses commandes.

## Le cerveau comme contexte

- Le cerveau (`.runtime/cerveau/lbt.sqlite`) est la seule source de données.
  - Le superviseur y extrait ce dont chaque tâche a besoin : fiche de page, mots-clés et volumes Semrush, maillage, décisions de l'utilisateur, promesses autorisées, Search Console, pages sœurs, concurrents classés.
  - Il dépose ces extraits dans le dossier de la tâche, avec leur empreinte. Ce sont les fonctions de `outils_seo`, `redaction_seo.fiche` et `contenus_seo.brief`.
- Un agent ne lit que ce dossier. Ses réponses ont un format imposé, que le superviseur vérifie.
- Les décisions de l'utilisateur font foi. Aucun chiffre, prix ni promesse absent du cerveau.
- Les sujets viennent d'abord de l'architecture validée : 57 pages prévues et non construites, dont 31 rattachées à une page existante.
  - Un sujet proposé hors de cette architecture (par la veille ou les détecteurs) est marqué « hors architecture » sur la carte de validation.

## Le calendrier

| Quand | Étape |
|---|---|
| Dimanche 19 h | Ouverture du cycle et analyste (de jour, tout de suite) |
| Nuit, à partir de 0 h | Veille, dans un créneau de nuit |
| Nuit, après la veille | Planning de Nina : 2 nouvelles pages par semaine au départ, plus des optimisations quand les données les justifient |
| Nuit | Rédaction, puis relecture, dans les créneaux où le quota Codex est libre (`quota_codex`) |
| Lundi matin | Les pages attendent dans « À valider », avec leur aperçu |
| Après validation | Page « programmée » à une date ; publication au lot ultérieur |

Un refus motivé renvoie la page au rédacteur avec votre motif, deux fois au plus, avec un budget propre. Le bouton « Pause » et le seuil de quota arrêtent les appels de modèle, comme dans noctua.

## Ce qui change dans le circuit Paperclip

- **Les missions documentaires** (`missions.py` : CMO → WRITER/RESEARCH → QA, deux validations) **restent telles quelles** pour les demandes ponctuelles.
- **L'agence** reprend leurs briques :
  - projet et espace de travail Paperclip, sous-tâches assignées aux agents, lancement par `heartbeat/invoke` ;
  - réponses rendues entre balises, plafonds d'usage, leçons ;
  - validation native `request_confirmation` en `human_only`.

  Elle a son propre enchaînement, sans validation de cadrage. Les agents travaillent dans le projet Paperclip « Agence SEO », visible dans le bureau Pixel.
- **Agents** : ceux déjà embauchés et qualifiés servent tels quels : « SEO IA » (Nina), « Contenus IA » (rédacteur), « QA et Brand Reviewer » (relecteur), « Recherche concurrentielle IA » (veille, lot 2). Un nouveau métier passerait par le parcours natif `agent-hires`, approuvé par l'utilisateur dans Paperclip.

## Les lots

1. **Socle et chaîne de création.**
   - Projet et agents Paperclip, file des tâches, planificateur du dimanche.
   - Nina planifie sur l'architecture, le rédacteur écrit, le relecteur contrôle.
   - Aperçu réel, puis validation dans l'Atelier et dans Paperclip.
2. **Analyste et veille**, qui alimentent le planning de Nina. **Fait le 10 novembre** (`coordination/agence_rapports.py`) : l'analyste est Nina (« SEO IA »), sur des chiffres calculés sans modèle ; la veille est « Recherche concurrentielle IA », recherche web publique en lecture seule, chaque observation avec son URL, mémoire d'une semaine sur l'autre. Une analyse ou une veille en échec n'arrête pas la semaine.
3. **Optimisation des pages publiées** (title, description, textes) d'après les détecteurs. Cela suppose le nouveau site en ligne.
4. **Publication** : PR, CI stricte, déploiement, retour arrière, selon l'hébergeur choisi.
