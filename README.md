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
# à compléter pendant le build
```
