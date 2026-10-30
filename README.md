# L’Atelier

## État actuel

**L’état et les priorités en vigueur sont dans [docs/REPRISE_DEVELOPPEMENT.md](docs/REPRISE_DEVELOPPEMENT.md).** Les consignes de projet sont dans [CLAUDE.md](CLAUDE.md). 

**Installer sur une machine :** `./atelier install`, voir [docs/INSTALLATION.md](docs/INSTALLATION.md). Tests : `./atelier test`.

La [bibliothèque visuelle](docs/BIBLIOTHEQUE_VISUELLE_2026-10-30.md) est accessible sur `http://127.0.0.1:8012/atelier/bibliotheque` : vignettes, liste, graphe de provenance et lecture centrale, depuis le bureau et les missions.

L'état actuel et les preuves sont dans [le bilan](docs/ETAT_DEPLOIEMENT.md). Le parcours de [missions documentaires réutilisables](docs/MISSIONS_REUTILISABLES.md) est installé et testé ; la [feuille de route du socle](docs/FEUILLE_ROUTE_SOCLE.md) définit les lots restant à construire. La contextualisation entreprise, notamment PY, est reportée à une phase ultérieure. Les sections ci-dessous décrivent le kit d'origine, pas l'ensemble des travaux réalisés depuis.

Ce dossier complète :
- `GUIDE_DEPLOIEMENT.md` : manuel pas à pas, phase par phase, sécurité, RAG, connecteurs, observabilité, visuel et recette.
- `CAHIER_DES_CHARGES.md` : exigences F-001…F-030, non fonctionnelles, architecture, risques et planning.

## Ce qui est réellement fourni

- Compose de **démonstration locale** n8n + PostgreSQL + Qdrant (pas Paperclip/OpenClaw).
- Script de génération de secrets locaux pour `.env`.
- Quatre exemples de fiches d'agents à adapter.
- Deux documents **100% fictifs** pour tester le RAG.
- Code de démonstration Ollama embeddings → Qdrant → API `/search` avec jeton.
- Schéma JSON pour un futur pont de visualisation Paperclip→CLAW3D (ce pont n'est PAS développé).

## Démarrage minimal

```bash
./ops/bootstrap-lab.sh
# examiner infra/.env, figer les images pour un vrai déploiement
cd infra
docker compose --env-file .env config
docker compose --env-file .env up -d db n8n qdrant
```

Puis suivre le chapitre 7 du guide pour le mini-RAG et les chapitres 2-5 pour Paperclip/agents/OpenClaw. Ce dépôt **n'installe pas automatiquement Paperclip, Agency Agents, Claude, Codex, Langfuse, OpenClaw ou CLAW3D** ; suivre leurs instructions officielles.

**Avertissement :** kit pédagogique ; comptes locaux simples ; ports sur localhost uniquement ; pas de multi-tenance sécurisée ; pas d'autorisation métier au niveau du RAG ; ne pas utiliser des données personnelles ou professionnelles sensibles avant renforcement, audit et validation juridique.
