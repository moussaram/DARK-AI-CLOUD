import { Playground } from '@/components/playground/playground';

export default async function PlaygroundPage({
  searchParams,
}: {
  searchParams: Promise<{ model?: string }>;
}) {
  const { model } = await searchParams;
  return <Playground initialModel={model} />;
}
