import { CatalogDetail } from '@/components/catalog/catalog-detail';

export default async function AdminCatalogEntryPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  return <CatalogDetail slug={slug} backHref="/admin/catalog" />;
}
