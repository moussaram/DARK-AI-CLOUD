'use client';

import { useEffect, useMemo, useRef, useState } from 'react';
import { categoryMeta } from '@/config/site';
import { useService } from '@/hooks/use-service';
import { listModels } from '@/services/models';
import type { ModelCategory } from '@/types';
import { Segmented } from '@/components/ui/segmented';
import { EmptyState, ErrorState, PageHeader, Skeleton } from '@/components/ui/states';
import { ImagePlayground } from './image-playground';
import { TextPlayground } from './text-playground';
import { VideoPlayground } from './video-playground';

const options = (Object.keys(categoryMeta) as ModelCategory[]).map((value) => ({
  value,
  label: categoryMeta[value].label,
}));

export function Playground({ initialModel }: { initialModel?: string }) {
  const { data, source, loading, error, reload } = useService(listModels, 'playground-models');
  const [category, setCategory] = useState<ModelCategory>('text');
  const [selection, setSelection] = useState<Partial<Record<ModelCategory, string>>>({});
  const applied = useRef(false);

  // Présélectionne le modèle passé dans l'URL (?model=...) une fois le catalogue chargé.
  useEffect(() => {
    if (applied.current || !data || !initialModel) return;
    const found = data.find((m) => m.id === initialModel);
    applied.current = true;
    if (found) {
      setCategory(found.category);
      setSelection((prev) => ({ ...prev, [found.category]: found.id }));
    }
  }, [data, initialModel]);

  const available = useMemo(() => (data ?? []).filter((m) => m.category === category), [data, category]);
  const modelId = selection[category] ?? available[0]?.id ?? '';
  const onModelChange = (id: string) => setSelection((prev) => ({ ...prev, [category]: id }));

  return (
    <div>
      <PageHeader
        title="API Playground"
        description="Préparez et testez vos requêtes. Aucune génération n'est simulée : tant que le backend n'est pas connecté, l'envoi est indiqué comme indisponible."
        source={source}
      />
      <div className="mb-6">
        <Segmented value={category} onChange={setCategory} options={options} label="Catégorie de modèle" />
      </div>

      {loading && <Skeleton className="h-96" />}
      {error && <ErrorState message={error} onRetry={reload} />}
      {!loading && !error && available.length === 0 && (
        <EmptyState title="Aucun modèle dans cette catégorie" description="Choisissez une autre catégorie." />
      )}
      {!loading && !error && available.length > 0 && (
        <>
          {(category === 'text' || category === 'code') && (
            <TextPlayground
              key={category}
              category={category}
              models={available}
              modelId={modelId}
              onModelChange={onModelChange}
            />
          )}
          {category === 'image' && (
            <ImagePlayground models={available} modelId={modelId} onModelChange={onModelChange} />
          )}
          {category === 'video' && (
            <VideoPlayground models={available} modelId={modelId} onModelChange={onModelChange} />
          )}
        </>
      )}
    </div>
  );
}
