'use client';

import { categoryMeta } from '@/config/site';
import { formatPricingSummary } from '@/config/pricing';
import { useService } from '@/hooks/use-service';
import { getModelPricing, listModels } from '@/services/models';
import type { AIModel } from '@/types';
import { Card } from '@/components/ui/card';
import { DataTable, type Column } from '@/components/ui/data-table';
import { ErrorState, Notice, Skeleton, SourceBadge } from '@/components/ui/states';
import { CategoryBadge } from '@/components/models/category';

const columns: Column<AIModel>[] = [
  {
    key: 'name',
    header: 'Modèle',
    sortValue: (m) => m.name,
    render: (m) => (
      <div>
        <p className="font-medium text-white">{m.name}</p>
        <p className="font-mono text-xs text-slate-500">{m.id}</p>
      </div>
    ),
  },
  { key: 'category', header: 'Catégorie', render: (m) => <CategoryBadge category={m.category} /> },
  {
    key: 'pricing',
    header: 'Tarification',
    render: (m) => {
      const lines = formatPricingSummary(getModelPricing(m.id));
      return lines.length > 0 ? (
        <ul className="space-y-0.5 text-slate-300">
          {lines.map((l) => (
            <li key={l}>{l}</li>
          ))}
        </ul>
      ) : (
        <span className="text-slate-500">Tarif non configuré</span>
      );
    },
  },
];

export function PricingTable() {
  const { data, source, loading, error, reload } = useService(listModels, 'pricing-models');

  if (loading) return <Skeleton className="h-64" />;
  if (error) return <ErrorState message={error} onRetry={reload} />;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <h2 className="text-xl font-semibold text-white">Grille tarifaire par modèle</h2>
        <SourceBadge source={source} />
      </div>
      <Notice tone="info">
        Les tarifs affichés proviennent de la configuration de la plateforme. Un modèle sans tarif configuré
        n'affiche aucun prix : aucun montant n'est présenté tant qu'il n'est pas officiellement publié.
      </Notice>
      <Card>
        <DataTable
          caption="Tarification par modèle"
          rows={data ?? []}
          columns={columns}
          searchText={(m) => `${m.name} ${m.id}`}
          searchPlaceholder="Rechercher un modèle…"
          filters={[
            {
              label: 'Catégorie',
              options: Object.entries(categoryMeta).map(([value, meta]) => ({ value, label: meta.label })),
              match: (m, value) => m.category === value,
            },
          ]}
          pageSize={8}
        />
      </Card>
    </div>
  );
}
