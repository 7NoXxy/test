# ads-pro desktop (Windows)

Générateur d'ads e-commerce **100 % local** : l'IA tourne sur ton PC via **Ollama** (gratuit, sans token d'API).

## Prérequis

1. **Python 3.12+** (pour lancer l'app en source ou la compiler)
2. **Ollama** : [ollama.com](https://ollama.com), puis un modèle local :
   ```bash
   ollama pull qwen2.5:7b
   ```
3. Un **token Admin API Shopify** en lecture (`read_products`), créé depuis ton admin Shopify

## Lancer l'app en local

```bash
cd desktop-app
pip install -r requirements.txt
python app.py
```

Dans l'onglet **Réglages**, renseigne :
- l'URL de ta boutique (`https://ta-boutique.myshopify.com`)
- ton token Admin API Shopify
- l'URL Ollama (`http://localhost:11434` par défaut) et le modèle (`qwen2.5:7b` par défaut)
- le dossier de sortie (images + CSV)

Puis **Produits → Charger les produits Shopify**, sélectionne des produits, **Générer les ads**,
relève dans **Relecture** et **Exporter en CSV**.

## Importer des produits sans API (CSV Shopify)

1. Dans l'admin Shopify → **Produits → Exporter** → télécharge le CSV de tes produits
2. Dans l'app → onglet **Produits** → **Importer un CSV Shopify…** → sélectionne le fichier
3. Coche les produits → **Générer les ads**

Cette méthode ne nécessite **aucun token Shopify** pour charger les produits.

## Images IA locales (AUTOMATIC1111 / Stable Diffusion)

1. Installe **AUTOMATIC1111 (Stable Diffusion WebUI)** sur ton PC Windows avec ta carte NVIDIA :
   https://github.com/AUTOMATIC1111/stable-diffusion-webui
2. Démarre-le (`webui-user.bat`) et place un modèle Stable Diffusion dans `models/Stable-diffusion`.
3. Dans l'app → **Réglages** : vérifie l'URL `http://127.0.0.1:7860` et laisse
   **« Générer les images IA avec Stable Diffusion »** coché.
4. Lance une génération : les images scenarios sont créées en IA locale, avec une **barre de progression**.

## Compiler l'exe Windows

```bash
cd desktop-app
pip install -r requirements-dev.txt
pyinstaller --noconfirm --onefile --windowed --collect-all PIL --name ads-pro app.py
```

L'exe se trouve dans `desktop-app/dist/ads-pro.exe`.

## Télécharger l'exe compilé

Le workflow GitHub (`.github/workflows/build-windows.yml`) compile l'exe Windows automatiquement :
- à chaque push sur `main` ou une branche `vibe/**` (tests + build),
- et publie l'exe sur la **Release `v0.1.0`** du repo quand le code arrive sur `main`.

Télécharge le .exe depuis la page **Releases** du repo GitHub.

## Tests

```bash
cd desktop-app
pip install -r requirements-dev.txt
python -m pytest tests -q
```
