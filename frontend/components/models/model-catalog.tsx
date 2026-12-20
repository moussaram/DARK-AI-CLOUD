'use client';

import { useMemo, useState } from 'react';
import { Search, SearchX } from 'lucide-react';
import { categoryMeta } from '@/config/site';
import { useService } from '@/hooks/use-service';
import { listModels } from '@/services/models';
import type { ModelCategory } from '@/types';
import { Input } from '@/components/ui/form';
import { Segmented } from '@/components/ui/segmented';
import { EmptyState, ErrorState, PageHeader, Skeleton } from '@/components/ui/states';
import { ModelCard } from './model-card';

type Filter = 'all' | ModelCategory;

const filterOptions: { value: Filter; label: string }[] = [
  { value: 'all', label: 'Tous' },
  { value: 'text', label: categoryMeta.text.label },
  { value: 'code', label: categoryMeta.code.label },
  { value: 'image', label: categoryMeta.image.label },
  { value: 'video', label: categoryMeta.video.label },
];

function isFilter(value: string | undefined): value is Filter {
  return value === 'all' || value === 'text' || value === 'code' || value === 'image' || value === 'video';
}

export function ModelCatalog({
  detailsBase,
  testBase,
  initialCategory,
  title = 'Modèles IA',
  description = 'Explorez les modèles du catalogue DARK AI CLOUD par catégorie.',
}: {
  detailsBase: string;
  testBase?: string;
  initialCategory?: string;
  title?: string;
  description?: string;
}) {
  const { data, source, loading, error, reload } = useService(listModels, 'models');
  const [filter, setFilter] = useState<Filter>(isFilter(initialCategory) ? initialCategory : 'all');
  const [query, setQuery] = useState('');

  const visible = useMemo(() => {
    const q = query.trim().toLowerCase();
    return (data ?? []).filter((model) => {
      if (filter !== 'all' && model.category !== filter) return false;
      if (!q) return true;
      return [model.name, model.id, model.description, ...model.capabilities].join(' ').toLowerCase().includes(q);
    });
  }, [data, filter, query]);

  return (
    <div>
      <PageHeader title={title} description={description} source={source} />

      <div className="mb-6 flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <Segmented value={filter} onChange={setFilter} options={filterOptions} label="Filtrer par catégorie" />
        <div className="relative w-full lg:w-72">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
          <Input
            aria-label="Rechercher un modèle"
            placeholder="Rechercher un modèle…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            className="pl-9"
          />
        </div>
      </div>

      {loading && (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3" aria-busy="true">
          {Array.from({ length: 6 }, (_, i) => (
            <Skeleton key={i} className="h-72" />
          ))}
        </div>
      )}
      {error && <ErrorState message={error} onRetry={reload} />}
      {!loading && !error && visible.length === 0 && (
        <EmptyState
          icon={SearchX}
          title="Aucun modèle trouvé"
          description="Modifiez votre recherche ou choisissez une autre catégorie."
        />
      )}
      {!loading && !error && visible.length > 0 && (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {visible.map((model) => (
            <ModelCard key={model.id} model={model} detailsBase={detailsBase} testBase={testBase} />
          ))}
        </div>
      )}
    </div>
  );
}
