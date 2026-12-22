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
