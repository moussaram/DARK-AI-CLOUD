import { Lab } from '@/components/lab/lab';

export default async function LabPage({ searchParams }: { searchParams: Promise<{ model?: string }> }) {
  const { model } = await searchParams;
  return <Lab initialModel={model} />;
}
