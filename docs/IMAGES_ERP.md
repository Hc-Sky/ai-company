# Images des articles de l'ERP : contrat de l'appel

Quand un aliment ou une boisson est créé (ou renommé) dans l'ERP, l'ERP appelle l'Atelier. L'Atelier génère une image
réaliste, détourée sur fond transparent, et la dépose dans Cloudflare R2. Pas de validation humaine. Code :
`coordination/images_erp.py` ; tableau de bord : page « Images des articles » de l'Atelier (`/images-erp`).

## Appel

```
POST https://<adresse de l'Atelier>/api/images-erp
Authorization: Bearer <IMAGES_HOOK_SECRET>
Content-Type: application/json

{
  "type": "ingredient",          // "ingredient" (inventory.items) ou "produit" (catalog.products)
  "id": 42,                      // identifiant de l'article dans sa table
  "nom": "Avocado",              // obligatoire, 200 caractères au plus
  "categorie": "food",           // facultatif : aide le modèle
  "sous_categorie": "fruit",     // facultatif
  "reference": "ING-00042",      // facultatif
  "details": "Hass, mûr",        // facultatif : précisions utiles à l'image
  "regenerer": false             // facultatif : true pour refaire l'image même si elle existe
}
```

Les noms anglais sont acceptés aussi (`name`, `category`, `subcategory`, `sku`, `description`, `source`).

## Réponse

Immédiate : la génération se fait ensuite, en une minute environ.

```
202 {"statut": "en_cours", "type": "ingredients", "id": 42, "cle": "erp/ingredients/42.webp",
     "url": "https://<domaine public R2>/erp/ingredients/42.webp", "message": "…"}
```

| Code | `statut` | Sens |
| --- | --- | --- |
| 202 | `en_cours` | image demandée ; elle sera à `url` dans une minute environ |
| 200 | `a_jour` | l'image existe déjà pour cette fiche (même nom, même catégorie) : rien à faire |
| 200 | `ignore` | article ignoré depuis l'Atelier (pas d'image voulue) |
| 200 | `plafond` | plafond d'images du jour atteint (40 par défaut) : fait plus tard par un rattrapage |
| 200 | `bloque` | trois échecs de génération pour cette fiche : à relancer depuis l'Atelier |
| 200 | `non_configure` | génération pas encore configurée côté Atelier |
| 400 | — | champ manquant ou invalide (`erreur` dit lequel) |
| 401 | — | jeton absent ou faux |

## Où lire l'image

- Adresse stable, constructible à partir de l'id : `https://<domaine public R2>/erp/ingredients/<id>.webp` ou
  `…/erp/produits/<id>.webp`. WebP 1024 × 1024 avec transparence.
- Manifeste : `https://<domaine public R2>/erp/index.json` liste toutes les images (`type`, `id`, `nom`, `url`, `version`,
  `genere_le`). Après une nouvelle version, ajouter `?v=<version>` à l'adresse pour passer le cache (1 h).
- Un renommage dans l'ERP suivi d'un nouvel appel donne une nouvelle version au même endroit.

## Accès depuis l'extérieur

L'Atelier tourne aujourd'hui sur un Mac, sans adresse publique. L'ERP pourra l'appeler une fois le tunnel Cloudflare
ouvert (`atelier.labelle-table.com`, voir `coordination/acces.py`). L'application Cloudflare Access du tunnel devra
accepter un jeton de service pour l'ERP : l'ERP envoie alors aussi `CF-Access-Client-Id` et `CF-Access-Client-Secret`.
