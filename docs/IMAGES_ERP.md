# Images des articles de l'ERP : contrat de l'appel

Quand un aliment ou une boisson est créé (ou renommé) dans l'ERP, l'ERP appelle l'Atelier. L'Atelier génère une image
réaliste, détourée sur fond transparent, et la dépose dans Cloudflare R2. Pas de validation humaine. Code :
`coordination/images_erp.py` ; tableau de bord : page « Images des articles » de l'Atelier (`/images-erp`).

## Appel

L'ERP envoie le corps de création de l'article, tel quel :

```
POST https://<adresse de l'Atelier>/api/images-erp
Authorization: Bearer <IMAGES_HOOK_SECRET>
Content-Type: application/json

{
  "name": "Avocat en dés",
  "nature": "brut",
  "category": "food",
  "family": "Fruits",
  "conservation": "ambient",
  "unit": "kg",
  "pickLocationId": "863628268183087",
  "threshold": 0,
  "supplierRef": { "supplierId": "…", "code": "AV-01", "packType": "carton", "packQuantity": 0, "price": 0 }
}
```

Ce que l'Atelier en retient :

| Champ | Usage |
| --- | --- |
| `name` | **obligatoire** (200 caractères au plus) : c'est lui qui décrit l'image. Préciser la forme : « Avocat » donne le fruit entier, « Avocat en dés » des dés, « Citron en rondelles » des rondelles. |
| `nature` | tout ce qui n'est pas `brut` est traité comme un aliment transformé (mis en scène seul, sans contenant). |
| `category`, `family` | aident le modèle (catégorie, famille). |
| `supplierRef.code` | gardé comme référence dans le tableau de bord. |
| `id` | facultatif. Sans `id`, le nom identifie l'image : deux articles au même nom (casse, accents et espaces ignorés) partagent la même image, générée une seule fois. Avec un `id` entier, l'image est propre à cet article. |
| `type` | facultatif : `ingredient` (par défaut) ou `produit`. |
| `details` | facultatif : précisions utiles à l'image (« rondelles entières », « melon charentais »). |
| `regenerer` | facultatif : `true` pour refaire l'image même si elle existe. |

Les autres champs (`unit`, `conservation`, `threshold`, `pickLocationId`, prix…) sont acceptés et ignorés. Les noms
français (`nom`, `categorie`, `sous_categorie`, `reference`) sont acceptés aussi.

## Réponse

Immédiate : la génération se fait ensuite, en 15 à 30 secondes.

```
202 {"statut": "en_cours", "type": "ingredients", "id": 168043713272393717,
     "cle": "erp/ingredients/168043713272393717.webp",
     "url": "https://<domaine public R2>/erp/ingredients/168043713272393717.webp", "message": "…"}
```

**`url` est le lien à enregistrer dans la fiche de l'article** : il ne change pas, et l'image y arrive dans les 15 à 30 s.

```
```

| Code | `statut` | Sens |
| --- | --- | --- |
| 202 | `en_cours` | image demandée ; elle sera à `url` dans 15 à 30 secondes |
| 200 | `a_jour` | l'image existe déjà pour ce nom (même catégorie, famille, nature) : `url` est déjà bonne |
| 200 | `ignore` | article ignoré depuis l'Atelier (pas d'image voulue) |
| 200 | `plafond` | plafond d'images du jour atteint (40 par défaut) : fait plus tard par un rattrapage |
| 200 | `bloque` | trois échecs de génération pour cette fiche : à relancer depuis l'Atelier |
| 200 | `non_configure` | génération pas encore configurée côté Atelier |
| 400 | — | champ manquant ou invalide (`erreur` dit lequel) |
| 401 | — | jeton absent ou faux |

## Où lire l'image

- Adresse stable : celle rendue dans `url` (`https://<domaine public R2>/erp/ingredients/<id>.webp`).
  WebP 1024 × 1024 avec transparence.
- Manifeste : `https://<domaine public R2>/erp/index.json` liste toutes les images (`images` : `source`, `erp_id`, `reference`,
  `nom`, `cle`, `url`, `version`, `a_jour`, `genere_le`, `octets`). Après une nouvelle version, ajouter `?v=<version>` à l'adresse pour passer le cache (1 h).
- Un renommage dans l'ERP suivi d'un nouvel appel donne une nouvelle version au même endroit.

## Accès depuis l'extérieur

Depuis le 18 décembre 2026, la génération tourne sur le serveur Hetzner « N8N » (l'Atelier du Mac ne génère plus) :

```
POST https://atelier.128-140-41-252.nip.io/api/images-erp
```

Le Caddy du serveur (celui du n8n) ne publie que cette route, en POST, corps de 32 Ko au plus ; toute autre adresse
répond 404, et l'Atelier lui-même reste fermé. `nip.io` est un service tiers de noms gratuits : pour la production, le
remplacer par un nom à soi (ex. `atelier-api.<domaine>`) en changeant seulement le bloc du Caddyfile. Si l'Atelier est un
jour publié derrière Cloudflare Access, l'application Access devra accepter un jeton de service pour l'ERP : l'ERP
enverra alors aussi `CF-Access-Client-Id` et `CF-Access-Client-Secret`.
