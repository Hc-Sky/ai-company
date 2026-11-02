# Fusion avec noctua — 2 novembre 2026

Décision de l'utilisateur : garder le visuel et les bons fonctionnements de [noctua](https://github.com/LemonProg/noctua), brancher le back de L'Atelier. noctua se consulte en lecture seule : aucun envoi vers ce dépôt.

## Front : on repart de noctua

Correction de l'utilisateur le même jour : le front n'est pas une adaptation du nôtre. `front/statique/` et les gabarits de `front/gabarits/` partent de noctua (HTMX, `style.css`, `agence.js`, Geist, Phosphor), `coordination/front.py` les alimente par les fonctions du portail. Le repeint de `interface/` fait auparavant est abandonné.

Après comparaison au vrai noctua lancé localement : ses écrans sont repris à l'identique et remplis avec les dossiers de mission réels (`coordination/tableau.py`, `coordination/graphiques.py` repris de noctua). Une mission n'a pas d'image : sa vignette est une miniature de son vrai document.

| Écran noctua | Écran L'Atelier | Données réelles |
| --- | --- | --- |
| Accueil | `/` | Bilan de semaine, tokens, temps, corrections, cache, dernier livrable |
| À valider | `/a-valider` | Document en grand, cartes Paperclip, raccourcis J K R E. Valider reste un clic : le raccourci V et le geste ont provoqué une validation involontaire sur LAB-92 |
| Calendrier | `/calendrier` | Étapes et missions par jour |
| (ajout) Mission en direct | `/missions/{id}` | Avancement, action réelle de l'agent, décision sur place, lien vers le bureau |
| (ajout) Alertes et fil d'activité | `/direct`, toutes les pages et l'Accueil | Décisions attendues, sans changer de page tout seul ; vrais événements |
| Aperçu du profil | `/livrables` | Miniatures des documents |
| Agents | `/agents`, vues Bureau (Pixel Agents) et Organisation | États Paperclip, chaînes de production |
| Statistiques | `/statistiques` | Usage par mission et plafonds |
| Nouveau brief | Nouvelle demande, `/demande` | Texte libre et fichiers joints : le cadrage déduit le travail, l’activité et l’équipe. Le moteur reste limité à analyse, benchmark et contenu ; le reste reçoit une réponse « indisponible » |
| Leçons, Recherche, Historique, Réglages | mêmes noms | Leçons, missions |

Pas repris : Veille tant qu'elle n'existe pas. Le quota de l'abonnement Codex n'étant pas connu, les jauges latérales comparent la dernière mission à ses plafonds.

| Reste sur l'ancien portail | Route | État |
| --- | --- | --- |
| Graphe et grande lecture de la Bibliothèque | `/atelier/bibliotheque`, lien depuis Réglages | À intégrer |
| Assistant écrit, brouillons, révision d'une demande | `/atelier/mission`, liens depuis Réglages, Calendrier et les fiches | À intégrer |

`interface/` sera retiré une fois ces trois lignes reprises.

## Ce qui reste à L'Atelier

Paperclip, superviseur, Codex et son isolation, cadrage → production → QA, validations humaines, Bibliothèque, bureau Pixel Agents, Ollama, Qdrant. Le moteur `claude -p` de noctua n'est pas repris : changer le moteur des agents reste un lot séparé.

## Plan

| Fonction de noctua | Décision pour L'Atelier | État |
| --- | --- | --- |
| Visuel (couleurs, Geist, Phosphor, composants) | Repris | Fait |
| Leçons tirées des rejets | Repris, avec suggestion par Ollama au lieu d'un agent Claude | Fait |
| Notifications ntfy, plage de silence | Accord de principe de l'utilisateur, pas tout de suite. Messages sans contenu | Plus tard |
| Jauge de consommation, pause au seuil | À adapter : `coordination/usage.py` compte les tokens par mission ; le quota Codex par fenêtre reste à vérifier | À faire |
| Page « À valider » unique, recherche | À reprendre sur les validations Paperclip | À faire |
| Bilan de la semaine sur l'accueil | À reprendre sur missions, leçons et consommation | À faire |
| Production de nuit | À reprendre pour les missions longues | À faire |
| Veille | À reprendre : rejoint l'étape « veille et audit récurrents » | À faire |
| Calendrier | À reprendre quand des routines existeront | Plus tard |
| Application installable, menu mobile | À reprendre | Plus tard |
| Mot de passe de l'interface | À reprendre à l'hébergement | Plus tard |
| Instagram, visuels, reels, sons, rushs, statistiques Instagram | Non repris : métier propre à HNC | Écarté |

## Leçons : fonctionnement

1. Un refus de cadrage ou de résultat, ou un verdict `NEEDS_REVISION` du QA, crée une leçon proposée (`coordination/lessons.py`, base `.runtime/missions/lessons.sqlite`).
2. L'assistant local Ollama suggère la cause et la règle à l'ouverture de la page Leçons. Le motif est traité comme une donnée.
3. L'utilisateur relit, reformule, choisit les rôles et la portée, puis valide ou refuse. Il peut aussi donner une leçon directement.
4. Une leçon validée entre dans les consignes des rôles concernés (`ops/executer-mission.py`), filtrée par activité. Le QA reçoit toutes les leçons de l'activité et traite un manquement comme un défaut. Le dossier de mission note les numéros appliqués (`lessons_applied`).

Limite : cela réduit fortement la répétition d'une erreur sans la rendre impossible. Un modèle peut ignorer une règle et le QA peut la manquer.
