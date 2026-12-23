import type { Metadata } from 'next';
import { CatalogList } from '@/components/catalog/catalog-list';

export const metadata: Metadata = { title: 'Catalogue des modèles' };

export default function CatalogPage() {
  return (
    <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
      <CatalogList detailsBase="/catalog" />
    </div>
  );
}
