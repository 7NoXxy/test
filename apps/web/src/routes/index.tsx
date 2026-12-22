import { useNavigate } from "@tanstack/react-router";
import { createFileRoute } from "@tanstack/react-router";
import {
  queryOptions,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { useState } from "react";

import {
  getApiV1Products,
  postApiV1Generations,
} from "@/api/generated/sdk.gen";
import { unwrap } from "@/api/unwrap";

const productsQuery = queryOptions({
  queryKey: ["products"],
  queryFn: () => unwrap(getApiV1Products({ throwOnError: true })),
});

const LANGUAGES = [
  { value: "fr", label: "Français" },
  { value: "en", label: "Anglais" },
  { value: "es", label: "Espagnol" },
  { value: "de", label: "Allemand" },
];

const Products = () => {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [selected, setSelected] = useState<ReadonlySet<number>>(new Set());
  const [language, setLanguage] = useState("fr");
  const { data: products = [], isPending, error } = useQuery(productsQuery);

  const refresh = useMutation({
    mutationFn: () =>
      unwrap(getApiV1Products({ query: { refresh: true }, throwOnError: true })),
    onSuccess: (data) => queryClient.setQueryData(["products"], data),
  });

  const generate = useMutation({
    mutationFn: (productIds: Array<number>) =>
      unwrap(
        postApiV1Generations({
          body: { product_ids: productIds, language },
          throwOnError: true,
        }),
      ),
    onSuccess: (generation) =>
      navigate({
        to: "/generations/$generationId",
        params: { generationId: generation.id },
      }),
  });

  const toggle = (id: number) => {
    setSelected((previous) => {
      const next = new Set(previous);
      if (next.has(id)) {
        next.delete(id);
      } else {
        next.add(id);
      }
      return next;
    });
  };

  return (
    <main className="mx-auto flex min-h-full max-w-3xl flex-col gap-6 p-8">
      <header className="flex flex-col gap-1">
        <h1 className="text-3xl font-semibold">ads-pro</h1>
        <p className="text-sm opacity-70">
          Sélectionne tes produits Shopify : l'app génère les images scenarios, les texts d'ads et
          les scripts UGC.
        </p>
      </header>

      <div className="flex flex-wrap items-center gap-3">
        <label className="flex items-center gap-2 text-sm">
          Langue des ads
          <select
            className="rounded border p-1"
            value={language}
            onChange={(event) => setLanguage(event.target.value)}
          >
            {LANGUAGES.map((item) => (
              <option key={item.value} value={item.value}>
                {item.label}
              </option>
            ))}
          </select>
        </label>
        <button
          type="button"
          className="rounded border px-3 py-1 text-sm"
          onClick={() => refresh.mutate()}
          disabled={refresh.isPending}
        >
          {refresh.isPending ? "Synchronisation…" : "Ractualiser Shopify"}
        </button>
      </div>

      {isPending && <p>Chargement des produits…</p>}
      {error && <p className="text-sm text-red-600">{error.message}</p>}
      {refresh.error && <p className="text-sm text-red-600">{refresh.error.message}</p>}

      <ul className="flex flex-col gap-3">
        {products.map((product) => (
          <li
            key={product.shopify_product_id}
            className="flex items-center gap-3 rounded-lg border p-3"
          >
            <input
              type="checkbox"
              checked={selected.has(product.shopify_product_id)}
              onChange={() => toggle(product.shopify_product_id)}
            />
            {product.image_url ? (
              <img
                src={product.image_url}
                alt=""
                className="h-12 w-12 rounded object-cover"
              />
            ) : null}
            <div className="flex flex-col">
              <span className="font-medium">{product.title}</span>
              <span className="text-sm opacity-70">
                {product.product_type}
                {product.price
                  ? ` · ${product.price} ${product.currency}`
                  : ""}
              </span>
            </div>
          </li>
        ))}
      </ul>

      {generate.error && (
        <p className="text-sm text-red-600">{generate.error.message}</p>
      )}
      <button
        type="button"
        className="rounded-lg bg-black px-4 py-2 text-white disabled:opacity-40"
        disabled={selected.size === 0 || generate.isPending}
        onClick={() => generate.mutate([...selected])}
      >
        {generate.isPending
          ? "Lancement de la génération…"
          : `Générer les ads (${selected.size} produit${selected.size > 1 ? "s" : ""})`}
      </button>
    </main>
  );
};

export const Route = createFileRoute("/")({
  component: Products,
});
