import { ModelCatalog } from '@/components/models/model-catalog';

export default async function DashboardModelsPage({
  searchParams,
}: {
  searchParams: Promise<{ category?: string }>;
}) {
  const { category } = await searchParams;
  return (
    <ModelCatalog
      detailsBase="/dashboard/models"
      initialCategory={category}
      title="AI Models"
      description="Découvrez les modèles disponibles et testez-les dans le playground."
    />
  );
}
