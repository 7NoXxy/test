"""ads-pro desktop : interface Windows (Tkinter), 100 % locale.

IA locale : Ollama pour les textes, AUTOMATIC1111 (Stable Diffusion) pour les images.
Lance avec `python app.py` depuis ce dossier, ou via l'exe compile (voir README).
"""

import json
import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageTk

from ads_pro.csv_import import import_products_csv
from ads_pro.exporter import export_csv
from ads_pro.generator import generate_ads
from ads_pro.models import AdAsset, Product
from ads_pro.ollama import SCENARIO_LABELS, OllamaClient, OllamaError
from ads_pro.sd import StableDiffusionClient
from ads_pro.shopify import ShopifyClient, ShopifyError

SETTINGS_PATH = Path.home() / "ads-pro-settings.json"
DEFAULT_OUTPUT_DIR = Path.home() / "Documents" / "ads-pro"
DEFAULT_SETTINGS = {
    "store_url": "",
    "token": "",
    "ollama_url": "http://localhost:11434",
    "ollama_model": "qwen2.5:7b",
    "sd_url": "http://127.0.0.1:7860",
    "use_sd": True,
    "output_dir": str(DEFAULT_OUTPUT_DIR),
}
LANGUAGES = ("fr", "en", "es", "de")


def load_settings() -> dict:
    settings = dict(DEFAULT_SETTINGS)
    if SETTINGS_PATH.exists():
        try:
            settings.update(json.loads(SETTINGS_PATH.read_text(encoding="utf-8")))
        except (json.JSONDecodeError, OSError):
            pass
    return settings


def save_settings(settings: dict) -> None:
    SETTINGS_PATH.write_text(json.dumps(settings, indent=2, ensure_ascii=False), encoding="utf-8")


class AdsProApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("ads-pro — générateur d'ads local (Ollama + Stable Diffusion)")
        self.geometry("1100x760")
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TButton", padding=6)
        style.configure("TLabel", font=("Segoe UI", 10))
        style.configure("TFrame", background="#f5f5f5")
        self.settings = load_settings()
        self.products: list[Product] = []
        self.selected: set[int] = set()
        self.assets: list[AdAsset] = []
        self.events: queue.Queue = queue.Queue()
        self.language_var = tk.StringVar(value="fr")
        self.progress_var = tk.DoubleVar(value=0)
        self.status_var = tk.StringVar(
            value="Charge tes produits Shopify ou importe un CSV pour commencer."
        )
        self._build_ui()
        self.after(100, self._poll_events)

    def _build_ui(self) -> None:
        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True)
        self.notebook = notebook
        self._build_products_tab(notebook)
        self._build_review_tab(notebook)
        self._build_settings_tab(notebook)
        ttk.Label(self, textvariable=self.status_var, anchor="w").pack(fill="x", padx=8, pady=4)

    def _build_products_tab(self, notebook: ttk.Notebook) -> None:
        tab = ttk.Frame(notebook, padding=8)
        notebook.add(tab, text="Produits")
        toolbar = ttk.Frame(tab)
        toolbar.pack(fill="x", pady=(0, 8))
        ttk.Button(toolbar, text="Charger les produits Shopify", command=self._load_products).pack(side="left")
        ttk.Button(toolbar, text="Importer un CSV Shopify…", command=self._import_csv).pack(side="left", padx=(8, 0))
        ttk.Label(toolbar, text="Langue des ads :").pack(side="left", padx=(16, 4))
        ttk.Combobox(toolbar, textvariable=self.language_var, values=LANGUAGES, state="readonly", width=4).pack(side="left")
        ttk.Button(toolbar, text="Générer les ads", command=self._start_generation).pack(side="right")
        self.progress_bar = ttk.Progressbar(tab, mode="determinate", maximum=100, variable=self.progress_var)
        self.progress_bar.pack(fill="x", pady=(0, 8))

        self.products_frame = ttk.Frame(tab)
        self.products_frame.pack(fill="both", expand=True)
        self._render_products()

    def _build_review_tab(self, notebook: ttk.Notebook) -> None:
        tab = ttk.Frame(notebook, padding=8)
        notebook.add(tab, text="Relecture")
        toolbar = ttk.Frame(tab)
        toolbar.pack(fill="x", pady=(0, 8))
        ttk.Button(toolbar, text="Exporter en CSV…", command=self._export_csv).pack(side="right")
        self.review_frame = ttk.Frame(tab)
        self.review_frame.pack(fill="both", expand=True)
        ttk.Label(self.review_frame, text="Lance une génération depuis l'onglet Produits.").pack()

    def _build_settings_tab(self, notebook: ttk.Notebook) -> None:
        tab = ttk.Frame(notebook, padding=8)
        notebook.add(tab, text="Réglages")
        fields = (
            ("store_url", "URL de la boutique Shopify"),
            ("token", "Token Admin API Shopify (lecture products)"),
            ("ollama_url", "URL Ollama local (textes)"),
            ("ollama_model", "Modèle Ollama (ex. qwen2.5:7b)"),
            ("sd_url", "URL Stable Diffusion / AUTOMATIC1111 (images)"),
            ("output_dir", "Dossier de sortie (images + CSV)"),
        )
        self.setting_vars: dict[str, tk.StringVar] = {}
        for row, (key, label) in enumerate(fields):
            ttk.Label(tab, text=label).grid(row=row, column=0, sticky="w", pady=4)
            var = tk.StringVar(value=str(self.settings.get(key, "")))
            self.setting_vars[key] = var
            ttk.Entry(tab, textvariable=var, width=70).grid(row=row, column=1, sticky="we", pady=4)
        tab.columnconfigure(1, weight=1)
        self.sd_enabled_var = tk.BooleanVar(value=bool(self.settings.get("use_sd", True)))
        ttk.Checkbutton(
            tab,
            text="Générer les images IA avec Stable Diffusion (AUTOMATIC1111)",
            variable=self.sd_enabled_var,
        ).grid(row=len(fields), column=0, columnspan=2, sticky="w", pady=6)
        ttk.Button(tab, text="Enregistrer les réglages", command=self._save_settings).grid(
            row=len(fields) + 1, column=1, sticky="e", pady=8
        )
        ttk.Label(
            tab,
            text="Prérequis : Ollama démarré + modèle installé (`ollama pull qwen2.5:7b`). "
            "Pour les images IA : AUTOMATIC1111 démarré (http://127.0.0.1:7860) avec un modèle Stable Diffusion. "
            "Le token Shopify reste stocké localement sur ce PC.",
            wraplength=700,
        ).grid(row=len(fields) + 2, column=0, columnspan=2, sticky="w", pady=8)

    def _save_settings(self) -> None:
        self.settings = {key: var.get().strip() for key, var in self.setting_vars.items()}
        self.settings["use_sd"] = self.sd_enabled_var.get()
        save_settings(self.settings)
        self.status_var.set("Réglages enregistrés.")
        messagebox.showinfo("ads-pro", "Réglages enregistrés.")

    def _render_products(self) -> None:
        for child in self.products_frame.winfo_children():
            child.destroy()
        canvas = tk.Canvas(self.products_frame)
        scrollbar = ttk.Scrollbar(self.products_frame, orient="vertical", command=canvas.yview)
        inner = ttk.Frame(canvas)
        inner.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        if not self.products:
            ttk.Label(inner, text="Aucun produit chargé.").pack(pady=8)
            return
        for product in self.products:
            var = tk.BooleanVar(value=product.id in self.selected)

            def toggle(product_id: int = product.id, variable: tk.BooleanVar = var) -> None:
                if variable.get():
                    self.selected.add(product_id)
                else:
                    self.selected.discard(product_id)

            var.trace_add("write", lambda *_args, toggle=toggle: toggle())
            price = f" · {product.price} {product.currency}" if product.price else ""
            ttk.Checkbutton(
                inner,
                text=f"{product.title} — {product.product_type}{price}",
                variable=var,
            ).pack(anchor="w", pady=2)

    def _load_products(self) -> None:
        self.status_var.set("Chargement des produits Shopify…")

        def worker() -> None:
            try:
                client = ShopifyClient(self.settings.get("store_url", ""), self.settings.get("token", ""))
                self.events.put(("products", client.list_products()))
            except ShopifyError as error:
                self.events.put(("error", str(error)))

        threading.Thread(target=worker, daemon=True).start()

    def _import_csv(self) -> None:
        path = filedialog.askopenfilename(filetypes=[("CSV Shopify", "*.csv")])
        if not path:
            return
        try:
            self.products = import_products_csv(Path(path))
        except Exception as error:
            messagebox.showerror("ads-pro", f"Import CSV impossible : {error}")
            return
        self.selected.clear()
        self._render_products()
        self.status_var.set(f"{len(self.products)} produit(s) importé(s) du CSV. Coche-les puis Générer les ads.")

    def _start_generation(self) -> None:
        if not self.selected:
            messagebox.showwarning("ads-pro", "Sélectionne au moins un produit.")
            return
        selected_products = [product for product in self.products if product.id in self.selected]
        self.progress_var.set(0)
        self.status_var.set("Génération en cours… (l'IA locale peut prendre quelques minutes)")

        def worker() -> None:
            try:
                ollama = OllamaClient(
                    self.settings.get("ollama_url", "http://localhost:11434"),
                    self.settings.get("ollama_model", "qwen2.5:7b"),
                )
                sd = None
                if self.settings.get("use_sd", True):
                    sd = StableDiffusionClient(self.settings.get("sd_url", "http://127.0.0.1:7860"))
                    if not sd.is_available():
                        self.events.put(
                            (
                                "error",
                                "Stable Diffusion (AUTOMATIC1111) injoignable. Démarre-le, ou décoche "
                                "« Générer les images IA » dans les Réglages.",
                            )
                        )
                        return
                output_dir = Path(self.settings.get("output_dir") or DEFAULT_OUTPUT_DIR)
                assets = generate_ads(
                    ollama,
                    selected_products,
                    self.language_var.get(),
                    output_dir,
                    progress=lambda message, done, total: self.events.put(("progress", (message, done, total))),
                    sd=sd,
                )
                self.events.put(("done", assets))
            except OllamaError as error:
                self.events.put(("error", str(error)))
            except Exception as error:  # l'UI doit toujours remonter l'erreur
                self.events.put(("error", f"Erreur inattendue : {error}"))

        threading.Thread(target=worker, daemon=True).start()

    def _poll_events(self) -> None:
        try:
            while True:
                event, payload = self.events.get_nowait()
                if event == "products":
                    self.products = payload
                    self._render_products()
                    self.status_var.set(f"{len(payload)} produit(s) Shopify chargé(s).")
                elif event == "progress":
                    message, done, total = payload
                    self.status_var.set(message)
                    if total:
                        self.progress_var.set(min(100.0, done * 100.0 / total))
                elif event == "done":
                    self.assets = payload
                    self._render_review()
                    self.notebook.select(1)
                    self.progress_var.set(100)
                    self.status_var.set(f"{len(payload)} ad(s) généré(s). Relis-les puis exporte en CSV.")
                elif event == "error":
                    self.progress_var.set(0)
                    self.status_var.set("Erreur.")
                    messagebox.showerror("ads-pro", payload)
        except queue.Empty:
            pass
        self.after(100, self._poll_events)

    def _render_review(self) -> None:
        for child in self.review_frame.winfo_children():
            child.destroy()
        if not self.assets:
            ttk.Label(self.review_frame, text="Aucun ad généré.").pack()
            return
        canvas = tk.Canvas(self.review_frame)
        scrollbar = ttk.Scrollbar(self.review_frame, orient="vertical", command=canvas.yview)
        inner = ttk.Frame(canvas)
        inner.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        for asset in self.assets:
            self._render_asset_card(inner, asset)

    def _render_asset_card(self, parent: ttk.Frame, asset: AdAsset) -> None:
        card = ttk.LabelFrame(
            parent,
            text=f"{asset.product.title} — {SCENARIO_LABELS.get(asset.scenario_key, asset.scenario_key)}",
            padding=8,
        )
        card.pack(fill="x", pady=6)
        if asset.image_path and Path(asset.image_path).exists():
            image = Image.open(asset.image_path)
            image.thumbnail((320, 320))
            photo = ImageTk.PhotoImage(image)
            label = ttk.Label(card, image=photo)
            label.image = photo
            label.pack(anchor="w", pady=(0, 6))
        content = asset.content
        for key, label, multiline in (
            ("hook", "Accroche", False),
            ("primary_text", "Texte principal", True),
            ("description", "Description", True),
            ("cta", "CTA", False),
            ("ugc_script", "Script UGC", True),
        ):
            value = getattr(content, key) or ""
            if not value and key == "ugc_script":
                continue
            ttk.Label(card, text=label).pack(anchor="w")
            if multiline:
                widget = tk.Text(card, height=3, width=90)
                widget.insert("1.0", value)
                widget.pack(fill="x", pady=(0, 4))
                widget.bind(
                    "<FocusOut>",
                    lambda _e, w=widget, field=key: setattr(content, field, w.get("1.0", "end-1c")),
                )
            else:
                var = tk.StringVar(value=value)
                var.trace_add("write", lambda *_args, v=var, field=key: setattr(content, field, v.get()))
                ttk.Entry(card, textvariable=var, width=90).pack(fill="x", pady=(0, 4))
        validated = tk.BooleanVar(value=asset.validated)
        validated.trace_add("write", lambda *_args, a=asset, v=validated: setattr(a, "validated", v.get()))
        ttk.Checkbutton(card, text="Validé", variable=validated).pack(anchor="w")

    def _export_csv(self) -> None:
        if not self.assets:
            messagebox.showwarning("ads-pro", "Génère des ads avant d'exporter.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            initialfile="ads-pro.csv",
            filetypes=[("CSV", "*.csv")],
        )
        if not path:
            return
        export_csv(self.assets, Path(path))
        self.status_var.set(f"CSV exporté : {path}")
        messagebox.showinfo("ads-pro", f"CSV exporté : {path}")


def main() -> None:
    AdsProApp().mainloop()


if __name__ == "__main__":
    main()
