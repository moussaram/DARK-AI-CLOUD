import type { Metadata } from 'next';
import { CatalogDetail } from '@/components/catalog/catalog-detail';

export const metadata: Metadata = { title: 'Fiche technique du modèle' };

export default async function CatalogEntryPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  return (
    <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
      <CatalogDetail slug={slug} />
    </div>
  );
}
