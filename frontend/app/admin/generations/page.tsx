'use client';

import { categoryMeta } from '@/config/site';
import { useService } from '@/hooks/use-service';
import { formatDateTime } from '@/lib/utils';
import { listGenerations } from '@/services/admin';
import type { AdminGeneration, ModelCategory } from '@/types';
import { GenerationStatusBadge } from '@/components/admin/badges';
import { CategoryBadge } from '@/components/models/category';
import { Card } from '@/components/ui/card';
import { DataTable, type Column } from '@/components/ui/data-table';
import { ErrorState, PageHeader, Skeleton } from '@/components/ui/states';

const columns: Column<AdminGeneration>[] = [
  { key: 'id', header: 'Génération', render: (g) => <span className="font-mono text-xs">{g.id}</span> },
  { key: 'date', header: 'Date', sortValue: (g) => g.date, render: (g) => formatDateTime(g.date) },
  { key: 'user', header: 'Utilisateur', render: (g) => g.user },
  { key: 'model', header: 'Modèle', render: (g) => <span className="font-mono text-xs">{g.model}</span> },
  { key: 'category', header: 'Catégorie', render: (g) => <CategoryBadge category={g.category} /> },
  { key: 'status', header: 'Statut', render: (g) => <GenerationStatusBadge status={g.status} /> },
  {
    key: 'duration',
    header: 'Durée',
    sortValue: (g) => g.durationSeconds ?? -1,
    render: (g) => (g.durationSeconds === null ? '—' : `${g.durationSeconds} s`),
  },
];

export default function AdminGenerationsPage() {
  const { data, source, loading, error, reload } = useService(listGenerations, 'admin-generations');
  return (
    <div>
      <PageHeader title="Generations" description="Suivi des générations de texte, code, image et vidéo." source={source} />
      {loading && <Skeleton className="h-72" />}
      {error && <ErrorState message={error} onRetry={reload} />}
      {data && !error && (
        <Card>
          <DataTable
            caption="Générations"
            rows={data}
            columns={columns}
            searchText={(g) => `${g.id} ${g.user} ${g.model}`}
            searchPlaceholder="Rechercher une génération…"
            filters={[
              {
                label: 'Catégorie',
                options: (Object.keys(categoryMeta) as ModelCategory[]).map((c) => ({ value: c, label: categoryMeta[c].label })),
                match: (g, v) => g.category === v,
              },
              {
                label: 'Statut',
                options: [
                  { value: 'queued', label: 'En file' },
                  { value: 'running', label: 'En cours' },
                  { value: 'completed', label: 'Terminée' },
                  { value: 'failed', label: 'Échouée' },
                ],
                match: (g, v) => g.status === v,
              },
            ]}
            pageSize={10}
          />
        </Card>
      )}
    </div>
  );
}
