'use client';

import Link from 'next/link';
import { useEffect, useMemo, useState } from 'react';
import { Search, SearchX } from 'lucide-react';
import { categoryMeta } from '@/config/site';
import { useService } from '@/hooks/use-service';
import { listCatalog } from '@/services/catalog';
import type { CatalogEntry, ModelCategory } from '@/types';
import { Badge } from '@/components/ui/badge';
import { buttonClasses } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { Input, Select } from '@/components/ui/form';
import { Segmented } from '@/components/ui/segmented';
import { EmptyState, ErrorState, Notice, PageHeader, Skeleton } from '@/components/ui/states';
import { CategoryBadge, CategoryIcon } from '@/components/models/category';
import { ND } from './format';

type Filter = 'all' | ModelCategory;
const options: { value: Filter; label: string }[] = [
  { value: 'all', label: 'Tous' },
  { value: 'code', label: categoryMeta.code.label },
  { value: 'text', label: categoryMeta.text.label },
  { value: 'image', label: categoryMeta.image.label },
  { value: 'video', label: categoryMeta.video.label },
];

function shortDescription(entry: CatalogEntry): string {
  const text = entry.datasheet.description;
  if (!text) return ND;
  const flat = text.replace(/\s+/g, ' ');
  return flat.length > 170 ? `${flat.slice(0, 170).trimEnd()}…` : flat;
}

export function CatalogList({ detailsBase = '/catalog' }: { detailsBase?: string }) {
  const { data, source, loading, error, reload } = useService(listCatalog, 'catalog');
  const [filter, setFilter] = useState<Filter>('all');
  const [family, setFamily] = useState('all');
  const [query, setQuery] = useState('');
  const [slow, setSlow] = useState(false);

  useEffect(() => {
    if (!loading) {
      setSlow(false);
      return;
    }
    const timer = setTimeout(() => setSlow(true), 5000);
    return () => clearTimeout(timer);
  }, [loading]);

  const families = useMemo(
    () => Array.from(new Set((data ?? []).filter((e) => filter === 'all' || e.category === filter).map((e) => e.family))),
    [data, filter],
  );
  const visible = useMemo(() => {
    const q = query.trim().toLowerCase();
    return (data ?? []).filter((e) => {
      if (filter !== 'all' && e.category !== filter) return false;
      if (family !== 'all' && e.family !== family) return false;
      return !q || [e.name, e.repo, e.family].join(' ').toLowerCase().includes(q);
    });
  }, [data, filter, family, query]);

  return (
    <div>
      <PageHeader
        title="Catalogue des modèles"
        description="Une fiche technique pour chaque version de modèle, issue des métadonnées officielles Hugging Face. Toute valeur non publiée est indiquée « Information non documentée »."
        source={source}
      />
      <div className="mb-6 flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <Segmented
          value={filter}
          onChange={(v) => {
            setFilter(v);
            setFamily('all');
          }}
          options={options}
          label="Filtrer par catégorie"
        />
        <div className="flex flex-col gap-3 sm:flex-row">
          <Select aria-label="Famille" value={family} onChange={(e) => setFamily(e.target.value)} className="sm:w-48">
            <option value="all">Toutes les familles</option>
            {families.map((f) => (
              <option key={f} value={f}>
                {f}
              </option>
            ))}
          </Select>
          <div className="relative w-full sm:w-72">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
            <Input aria-label="Rechercher une version" placeholder="Rechercher une version…" value={query}
              onChange={(e) => setQuery(e.target.value)} className="pl-9" />
          </div>
        </div>
      </div>

      {loading && (
        <div aria-busy="true">
          {slow && (
            <Notice tone="info" title="Chargement en cours">
              Le serveur utilise une offre gratuite : il se met en veille après 15 minutes d'inactivité et peut
              mettre jusqu'à une minute à redémarrer. Le catalogue s'affichera dès sa réponse ; en cas d'échec une
              erreur explicite sera indiquée.
            </Notice>
          )}
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {Array.from({ length: 6 }, (_, i) => (
              <Skeleton key={i} className="h-60" />
            ))}
          </div>
        </div>
      )}
      {error && <ErrorState message={error} onRetry={reload} />}
      {!loading && !error && visible.length === 0 && (
        <EmptyState icon={SearchX} title="Aucune fiche disponible"
          description="Les fiches apparaissent après leur synchronisation avec Hugging Face. Modifiez la recherche ou réessayez dans quelques minutes." />
      )}
      {!loading && !error && visible.length > 0 && (
        <>
          <p className="mb-3 text-sm text-slate-500">{visible.length} version(s)</p>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {visible.map((e) => (
              <Card key={e.slug} className="flex h-full flex-col p-5 transition hover:border-ink-500 hover:shadow-glow">
                <div className="flex items-start gap-3">
                  <CategoryIcon category={e.category} />
                  <div className="min-w-0">
                    <h3 className="truncate text-base font-semibold text-white">{e.name}</h3>
                    <p className="truncate font-mono text-xs text-slate-500">{e.repo}</p>
                  </div>
                </div>
                <div className="mt-4 flex flex-wrap gap-2">
                  <CategoryBadge category={e.category} />
                  <Badge>{e.family}</Badge>
                  <Badge tone={e.deploymentStatus === 'Déployé et disponible' ? 'green' : 'neutral'}>{e.deploymentStatus}</Badge>
                </div>
                <p className="mt-3 flex-1 text-sm leading-relaxed text-slate-400">{shortDescription(e)}</p>
                <p className="mt-3 text-xs text-slate-500">{e.installationStatus}</p>
                <Link href={`${detailsBase}/${e.slug}`} className={`${buttonClasses('secondary', 'sm')} mt-4`}>
                  Voir les détails
                </Link>
              </Card>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
