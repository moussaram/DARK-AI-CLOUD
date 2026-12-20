import { ModelDetail } from '@/components/models/model-detail';

export default async function DashboardModelDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <ModelDetail id={id} backHref="/dashboard/models" />;
}
