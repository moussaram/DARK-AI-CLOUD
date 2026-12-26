import type { Metadata } from 'next';
import { ModelCatalog } from '@/components/models/model-catalog';

export const metadata: Metadata = { title: 'Modèles IA' };

export default async function PublicModelsPage({
  searchParams,
}: {
  searchParams: Promise<{ category?: string }>;
}) {
  const { category } = await searchParams;
  return (
    <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
      <ModelCatalog detailsBase="/models" initialCategory={category} live />
    </div>
  );
}
