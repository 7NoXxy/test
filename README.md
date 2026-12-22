# ads-pro

Générateur d'ads pro pour un business e-commerce Shopify, construit sur Mistral Studio (app + workflow + agent).

## Ce que fait l'app

1. **Products** : récupère tes produits Shopify en lecture seule (API Admin, token secret) et permet de sélectionner 1 ou plusieurs produits, avec choix de la langue et des formats.
2. **Génération** : pour chaque produit, le workflow `generate_ads` :
   - récupère la fiche produit et la photo fournisseur,
   - analyse le produit (type, testable en vidéo ou non),
   - génère des **images scenarios** adaptées au produit (`productbenefits`, `productintest`, `beforeafter`, `reviewpower`, `productpackaging`, …) via le tool natif de génération d'images,
   - génère des **ads optimisés** (textes + visuels) au style naturel « photo de shooting », et des **scripts UGC vidéo** pour les produits testables en démo.
3. **Review** : relecture et édition inline des ads dans le tableau de bord, statut brouillon / validé.
4. **Export CSV** des ads générés.

## Stack

- Mistral Apps (frontend + API + Postgres + worker workflow)
- Workflows SDK (`mistralai-workflows`)
- Agents SDK avec tool natif `image_generation`
- API Admin Shopify (lecture seule)

## Prérequis

- Un secret workspace `SHOPIFY_ADMIN_TOKEN` (token Admin API Shopify, scope lecture products) et l'URL de la boutique configurés dans l'app
- Un plan pay-as-you-go ou Enterprise pour le déploiement managé

## Développement

```bash
bun run install-all        # après clonage ou changement de dépendance/capability
mistral apps dev           # stack locale complète (API, web, worker)
bun run check              # build + checks de tous les projets
```

- Configuration Shopify : renseigne `SHOPIFY_STORE_URL` et `SHOPIFY_ADMIN_TOKEN` dans `.env`
  (en déploiement, le token vient du secret workspace `SHOPIFY_ADMIN_TOKEN`).
- Routes API : `/api/v1/products`, `/api/v1/generations`, `/api/v1/assets` (OpenAPI dans
  `apps/api/openapi.json`, client TS généré dans `apps/web/src/api/generated`).
- Workflow : `generate_ads` dans `apps/worker/src/worker/workflows/generate_ads.py`.
- Migrations : `packages/py/db/src/db/migrations/versions/`, appliquées au pré-start du déploiement.

## Déploiement

Commit et push d'abord, puis `mistral apps deploy` (repo GitHub avec l'app GitHub Mistral
installée, plan pay-as-you-go ou Enterprise).
