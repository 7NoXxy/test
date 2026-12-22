import { createFileRoute } from "@tanstack/react-router";
import {
  queryOptions,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { useState } from "react";

import {
  getApiV1GenerationsGenerationId,
  patchApiV1AssetsAssetId,
} from "@/api/generated/sdk.gen";
import type { AssetOut } from "@/api/generated/types.gen";
import { unwrap } from "@/api/unwrap";
import { env } from "@/env";

const SCENARIO_LABELS: Record<string, string> = {
  productbenefits: "Bénéfices du produit",
  productintest: "Test du produit",
  beforeafter: "Avant / après",
  reviewpower: "Preuve sociale",
  productpackaging: "Packaging",
};

const generationQuery = (generationId: string) =>
  queryOptions({
    queryKey: ["generation", generationId],
    queryFn: () =>
      unwrap(
        getApiV1GenerationsGenerationId({
          path: { generation_id: generationId },
          throwOnError: true,
        }),
      ),
    refetchInterval: (query) =>
      query.state.data?.status === "running" ? 3000 : false,
  });

const EditableField = ({
  asset,
  field,
  label,
  multiline = false,
}: {
  asset: AssetOut;
  field: string;
  label: string;
  multiline?: boolean;
}) => {
  const queryClient = useQueryClient();
  const [value, setValue] = useState(() => String(asset.content[field] ?? ""));
  const patch = useMutation({
    mutationFn: () =>
      unwrap(
        patchApiV1AssetsAssetId({
          path: { asset_id: asset.id },
          body: { content: { [field]: value } },
          throwOnError: true,
        }),
      ),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["generation"] }),
  });
  const save = () => {
    if (value !== String(asset.content[field] ?? "")) {
      patch.mutate();
    }
  };
  return (
    <label className="flex flex-col gap-1 text-sm">
      <span className="font-medium">{label}</span>
      {multiline ? (
        <textarea
          className="rounded border p-2"
          rows={3}
          value={value}
          onChange={(event) => setValue(event.target.value)}
          onBlur={save}
        />
      ) : (
        <input
          className="rounded border p-2"
          value={value}
          onChange={(event) => setValue(event.target.value)}
          onBlur={save}
        />
      )}
      {patch.error ? (
        <span className="text-red-600">{patch.error.message}</span>
      ) : null}
    </label>
  );
};

const StatusToggle = ({ asset }: { asset: AssetOut }) => {
  const queryClient = useQueryClient();
  const patch = useMutation({
    mutationFn: () =>
      unwrap(
        patchApiV1AssetsAssetId({
          path: { asset_id: asset.id },
          body: { status: asset.status === "validated" ? "draft" : "validated" },
          throwOnError: true,
        }),
      ),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["generation"] }),
  });
  return (
    <label className="flex items-center gap-2 text-sm">
      <input
        type="checkbox"
        checked={asset.status === "validated"}
        onChange={() => patch.mutate()}
      />
      Validé
      {patch.error ? <span className="text-red-600">{patch.error.message}</span> : null}
    </label>
  );
};

const AssetCard = ({ asset }: { asset: AssetOut }) => (
  <article className="flex flex-col gap-3 rounded-lg border p-4">
    <header className="flex items-center justify-between gap-3">
      <h3 className="font-medium">
        {SCENARIO_LABELS[asset.scenario_key] ?? asset.scenario_key}
      </h3>
      <StatusToggle asset={asset} />
    </header>
    {asset.content["image_file_id"] ? (
      <img
        src={`${env.VITE_API_URL}/api/v1/assets/${asset.id}/image`}
        alt={asset.product_title}
        className="max-h-64 rounded object-contain"
      />
    ) : null}
    <EditableField asset={asset} field="hook" label="Accroche" />
    <EditableField asset={asset} field="primary_text" label="Texte principal" multiline />
    <EditableField asset={asset} field="description" label="Description" multiline />
    <EditableField asset={asset} field="cta" label="CTA" />
    {asset.content["ugc_script"] ? (
      <EditableField asset={asset} field="ugc_script" label="Script UGC vidéo" multiline />
    ) : null}
  </article>
);

const Review = () => {
  const { generationId } = Route.useParams();
  const { data: generation, isPending, error } = useQuery(generationQuery(generationId));

  if (isPending) {
    return <main className="p-8">Chargement de la génération…</main>;
  }
  if (error || !generation) {
    return (
      <main className="p-8 text-sm text-red-600">
        {error?.message ?? "Generation introuvable"}
      </main>
    );
  }

  const groups = new Map<number, { title: string; assets: Array<AssetOut> }>();
  for (const asset of generation.assets) {
    const group = groups.get(asset.shopify_product_id) ?? {
      title: asset.product_title,
      assets: [],
    };
    group.assets.push(asset);
    groups.set(asset.shopify_product_id, group);
  }

  return (
    <main className="mx-auto flex min-h-full max-w-4xl flex-col gap-6 p-8">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-col gap-1">
          <h1 className="text-2xl font-semibold">Relecture des ads</h1>
          <p className="text-sm opacity-70">
            Langue : {generation.language} · Statut : {generation.status}
          </p>
        </div>
        <a
          className="rounded border px-3 py-1 text-sm"
          href={`${env.VITE_API_URL}/api/v1/generations/${generationId}/export`}
          download
        >
          Télécharger le CSV
        </a>
      </header>

      {generation.status === "running" ? (
        <p className="text-sm">
          Génération en cours… cette page se met à jour toute seule.
        </p>
      ) : null}
      {generation.status === "failed" ? (
        <p className="text-sm text-red-600">
          Échec de la génération : {generation.error ?? "erreur inconnue"}
        </p>
      ) : null}

      {[...groups.values()].map((group) => (
        <section key={group.title} className="flex flex-col gap-3">
          <h2 className="text-lg font-semibold">{group.title}</h2>
          {group.assets.map((asset) => (
            <AssetCard key={asset.id} asset={asset} />
          ))}
        </section>
      ))}
    </main>
  );
};

export const Route = createFileRoute("/generations/$generationId")({
  component: Review,
});
