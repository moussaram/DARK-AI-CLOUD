import type { Metadata } from 'next';
import { ModelDetail } from '@/components/models/model-detail';

export const metadata: Metadata = { title: 'Détails du modèle' };

export default async function PublicModelDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return (
    <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
      <ModelDetail id={id} backHref="/models" live />
    </div>
  );
}
