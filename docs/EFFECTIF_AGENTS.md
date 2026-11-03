# Effectif des agents : qui embaucher dans Agency Agents

Proposition du 2 novembre 2026, vague 1 validée par l'utilisateur le même jour. **Embauchés et qualifiés sur un cas fictif : relation client (LAB-104), propositions commerciales (LAB-108), contenus (LAB-109), preuves dans `docs/recettes/metier-*.json`** (`coordination/metiers.json`, `agents/metiers/`). Le reste n'est pas installé. Source : Agency Agents, commit `b37b5bb` du 24 octobre 2026, 283 profils. Le tri repose sur les noms, descriptions et sections de chaque profil ; un profil retenu est relu en entier au moment de son adaptation.

## Ce qu'une embauche change vraiment

Un profil Agency Agents apporte une façon de travailler : méthode, grille, critères de qualité. Il n'apporte ni accès, ni outil, ni droit d'agir. Un agent « Instagram » embauché aujourd'hui rédige des posts ; il ne publie rien et ne fabrique aucune image. Le tableau distingue donc le métier de ce qu'il faut construire pour qu'il l'exerce.

L'équipe reste **CMO → producteur → QA**, en séquence, avec les validations humaines. Un métier embauché est un agent Paperclip dédié, approuvé par un humain et visible dans l'organigramme et le bureau. Il prend le siège du producteur quand le cadrage le retient : il n'ajoute aucune étape et garde la même isolation.

## En poste

| Rôle technique | Profil d'origine | Travail |
|---|---|---|
| CMO | `product-trend-researcher` | Cadrage |
| WRITER | `research-synthesist` | Analyse et rédaction |
| RESEARCH | `product-trend-researcher` | Benchmark |
| QA | `testing-reality-checker` | Contrôle des preuves |
| SEO (pilote, siège WRITER) | `marketing-seo-specialist` | Architecture de site, sans audit technique |

## Les packages

**Vague** : 1 = travaille dès l'adaptation, sur les documents fournis. 2 = après la fabrication de PDF. 3 = après les connecteurs. 4 = après un parcours de développement.

### Relation client

| Vague | Profil | Travail pour nous | Ce qui manque |
|---|---|---|---|
| 1 | `hospitality-guest-services` | Brouillons de réponse, préparation d'arrivée à bord, traitement d'une plainte, suivi après séjour. Profil écrit pour l'hôtellerie : à transposer à la conciergerie de yacht | Exemples de ton et procédures. Pas d'envoi |
| 3 | `marketing-email-strategist` | Séquences de relance, segmentation clients | Salesforce, messagerie, consentements |

### Commercial

| Vague | Profil | Travail pour nous | Ce qui manque |
|---|---|---|---|
| 1 | `sales-proposal-strategist` | Propositions de location, offres plateaux séminaires, offre croisée PY, La Belle Table et Sea Toys | Tarifs et disponibilités fournis et validés : il n'en invente aucun |
| 1, sur données | `specialized-pricing-analyst` | Grilles de prix plateaux et jouets nautiques, comparaison de marges | Coûts réels. Sans eux, il ne produit qu'une méthode |
| 3 | `sales-pipeline-analyst` | Santé du pipeline, opportunités qui dorment | Salesforce |

### Marketing et contenu

| Vague | Profil | Travail pour nous | Ce qui manque |
|---|---|---|---|
| 1 | `marketing-content-creator` et `marketing-instagram-curator`, fusionnés en un métier | Calendrier éditorial, textes de posts, briefs de visuels | Publication et images : hors périmètre |
| 1 (pilote en place) | `marketing-seo-specialist` | Architecture de site, briefs de pages | Search Console et crawl pour un vrai audit |
| Réserve | `paid-media-creative-strategist` | Annonces, si un budget publicitaire existe | Budget : inconnu à ce jour |

### Studio visuel

Lots livrés sans embauche : le PDF d'une proposition validée (`coordination/pdf.py`), et les schémas et comparatifs en image (`coordination/visuels.py`) : l'agent écrit un fragment HTML, le superviseur le nettoie et le rend, sans modèle. Sans charte fournie, le style reste neutre. Agent Studio visuel embauché (`design-visual-storyteller`, `engineering-data-visualization-engineer`), qualifié sur LAB-124, cas fictif.

| Vague | Profil | Travail pour nous | Ce qui manque |
|---|---|---|---|
| 2 | `specialized-document-generator` | PDF, présentations, tableaux à partir d'un livrable validé | Chaîne de fabrication dans le bac à sable, contrôle du rendu |
| 2 | `design-brand-guardian` | Charte de PY, La Belle Table et Sea Toys, contrôle de cohérence | Logos, couleurs, exemples de chaque marque |
| 2 | `testing-evidence-collector` | QA visuel : refuse sur capture d'écran, pas sur déclaration | Captures dans le parcours |
| Réserve | `design-image-prompt-engineer` | Prompts d'images | Générateur d'images, règle contre les faux bateaux présentés comme réels |

### Automatisation et données

| Vague | Profil | Travail pour nous | Ce qui manque |
|---|---|---|---|
| 1 | `automation-governance-architect` | Dire ce qui mérite une automatisation n8n, avec risque, reprise et responsable, avant d'en construire une | Description des tâches répétitives |
| 1, avant tout connecteur | `data-privacy-officer` | Cadre RGPD avant d'ouvrir Notion et Salesforce aux agents. Préparation : ne remplace pas un avis juridique | Registre des données, aujourd'hui inexistant |
| 3 | `specialized-salesforce-architect`, `specialized-mcp-builder` | Concevoir les connexions | Accès Notion et Salesforce, « à terme » selon l'utilisateur |
| 3 | `support-analytics-reporter` | Tableaux de bord | Données réelles |

### Développement

| Vague | Profil | Travail pour nous | Ce qui manque |
|---|---|---|---|
| 4 | `engineering-minimal-change-engineer` | Corrections bornées, sans refonte | Parcours de développement : branche isolée, tests, validation avant fusion |
| 4 | `engineering-rapid-prototyper` | Prototypes et maquettes | Idem |
| 4 | `engineering-code-reviewer` | Relecture indépendante, en siège QA | Idem |

Total : 20 nouveaux profils sur 283 pour 18 métiers : 6 métiers en vague 1 (7 profils, le SEO étant déjà là), 3 en vague 2, 5 en vague 3, 3 en vague 4 et 2 en réserve. Les prochaines vagues ne se décident qu'une fois leur capacité construite.

## Le reste du catalogue

| Écartés | Pourquoi |
|---|---|
| Jeu vidéo, SIG, informatique spatiale, santé, académique (49) | Hors de nos activités |
| Chine : WeChat, Douyin, Baidu, etc. (24) | Marché non visé |
| `marketing-carousel-growth-engine` | Génère et publie seul : contraire à la validation humaine |
| `accounts-payable-agent` | Exécute des paiements |
| `language-translator` | Espagnol ↔ anglais uniquement |
| `recruitment-specialist` | Centré sur les plateformes chinoises de recrutement |
| `customer-service`, `support-support-responder` | Doublons de `hospitality-guest-services` |
| `specialized-chief-of-staff`, `agents-orchestrator` | Coordination déjà assurée par le superviseur déterministe ; contraire à l'absence de délégation libre |
| `engineering-pdf-engine-architect` | 34 Ko pour construire un moteur PDF, pas pour produire un document |
| Finance et comptabilité | Aucune donnée disponible aujourd'hui |

## Ce que le catalogue n'a pas

- **Aucun profil yachting, nautique ou traiteur** : aucune occurrence de ces métiers dans les 283. Cette connaissance vient de nos sources, pas d'un profil.
- **Traduction français ↔ anglais et recrutement en France** : à écrire nous-mêmes si le besoin est confirmé.

## Ce qu'une embauche demande techniquement

1. **Adapter le profil** à 2 Ko environ. Le profil brut de `hospitality-guest-services` fait 27 773 caractères, soit environ 7 000 tokens (estimation) ajoutés à chaque appel du producteur. Les profils en poste font de 589 à 2 010 octets.
2. **Le rendre vérifiable** : version amont dans `vendor/agency-agents/`, empreintes, contrôles propres dans `coordination/capabilities.json`.
3. **L'inscrire au registre** : `coordination/metiers.json`, distinct du pilote SEO de `coordination/professions.py`, qui garde son propre parcours.
4. **Le faire approuver** : `ops/embaucher-metiers.py` passe par `agent-hires` ; l'approbation se fait dans Paperclip, jamais à la place de l'utilisateur. Relancer le script ensuite met l'agent en pause.
5. **Le qualifier** : une mission réelle par métier, validée par un humain, avant de le déclarer actif. L'adaptateur reste Codex local.

Le CMO propose le métier, sans appel de modèle supplémentaire ; la carte « Lancer la mission » l'affiche et l'humain garde la décision.

## Agent SEO (3 novembre 2026)

Le pilote SEO devient un métier et un agent Paperclip (`SEO IA`, Nina) : architecture, cocon, plan éditorial et briefs de pages, en documentaire. Qualifié sur LAB-140, cas fictif, validé après une reprise (250 842 tokens, `docs/recettes/metier-seo-140.json`). Le premier livrable était un récap de 150 mots : cette règle des visuels ne vaut plus que pour le Studio visuel. Le cycle hebdomadaire calqué sur noctua viendra avec le site (voir `docs/PLAN_SITE_SEO.md`).
