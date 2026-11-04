# Brancher Search Console et Analytics (lecture seule)

Guide pour la personne qui administre les comptes Google de l'entreprise. Durée : environ 15 minutes. L'Atelier ne reçoit qu'un **accès en lecture** : il ne peut rien modifier, ni dans Search Console, ni dans Analytics.

## 1. Projet Google Cloud (compte de l'entreprise)

1. Sur **console.cloud.google.com**, créer un projet `atelier-lbt-seo`.
2. **API et services → Bibliothèque** : activer **Google Search Console API** et **Google Analytics Data API**.
3. **IAM et administration → Comptes de service → Créer** : nom `atelier-lecture`, **aucun rôle**. Noter son adresse (`atelier-lecture@….iam.gserviceaccount.com`).
4. Sur ce compte de service, **Clés → Ajouter une clé → JSON**. Le fichier téléchargé est un **secret** : il se transmet à la main, jamais par e-mail ni par messagerie.

Si la création de clé est interdite par une règle d'administration (`iam.disableServiceAccountKeyCreation`), il faut le signaler : une autre méthode existe, par connexion OAuth.

## 2. Accès en lecture

- **Search Console :** propriété de La Belle Table → **Paramètres → Utilisateurs et autorisations → Ajouter un utilisateur**, avec l'adresse du compte de service et l'autorisation **Restreinte**.
- **Analytics (GA4) :** **Administration → Gestion des accès à la propriété → Ajouter des utilisateurs**, avec la même adresse et le rôle **Lecteur**.

## 3. Informations à transmettre

- Le fichier de clé (déposé sur le Mac de l'Atelier).
- La propriété Search Console exacte : `sc-domain:labelle-table.com` (propriété de domaine) ou `https://www.labelle-table.com/` (préfixe d'URL).
- L'identifiant numérique de la propriété GA4 (**Administration → Paramètres de la propriété**).

## 4. Côté Atelier

```
.runtime/rag-venv/bin/python ops/google-seo.py configurer --cle ~/Downloads/<fichier>.json --gsc "sc-domain:labelle-table.com" --ga4 <identifiant>
.runtime/rag-venv/bin/python ops/google-seo.py tester
```

La clé est rangée dans `.runtime/google/` (droits 600, hors Git) ; supprimer ensuite la copie téléchargée. L'horloge de l'Atelier récupère alors l'historique (16 mois), puis les derniers jours chaque matin après 7 h. Nina et le rapport du lundi s'en servent automatiquement.

Pour retirer l'accès : supprimer le compte de service dans Google Cloud, ou le retirer de Search Console et d'Analytics.
