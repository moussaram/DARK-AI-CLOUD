import Link from 'next/link';
import { formatPricingSummary } from '@/config/pricing';
import { getModelPricing } from '@/services/models';
import type { AIModel } from '@/types';
import { buttonClasses } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Card } from '@/components/ui/card';
import { CategoryBadge, CategoryIcon, StatusBadge } from './category';

export function ModelCard({
  model,
  detailsBase,
  testBase = '/dashboard/playground',
}: {
  model: AIModel;
  detailsBase: string;
  testBase?: string;
}) {
  const priceLines = formatPricingSummary(getModelPricing(model.id));

  return (
    <Card className="flex h-full flex-col p-5 transition hover:border-ink-500 hover:shadow-glow">
      <div className="flex items-start gap-3">
        <CategoryIcon category={model.category} />
        <div className="min-w-0">
          <h3 className="truncate text-base font-semibold text-white">{model.name}</h3>
          <p className="truncate font-mono text-xs text-slate-500">{model.id}</p>
        </div>
      </div>

      <div className="mt-4 flex flex-wrap gap-2">
        <CategoryBadge category={model.category} />
        <StatusBadge status={model.status} />
      </div>

      <p className="mt-3 flex-1 text-sm leading-relaxed text-slate-400">{model.description}</p>

      <ul className="mt-4 flex flex-wrap gap-1.5" aria-label="Capacités">
        {model.capabilities.map((capability) => (
          <li key={capability}>
            <Badge>{capability}</Badge>
          </li>
        ))}
      </ul>

      <p className="mt-4 text-xs text-slate-500">
        {priceLines.length > 0 ? priceLines.join(' · ') : 'Tarif non configuré'}
      </p>

      <div className="mt-4 grid grid-cols-2 gap-2">
        <Link href={`${detailsBase}/${model.id}`} className={buttonClasses('secondary', 'sm')}>
          Voir les détails
        </Link>
        <Link href={`${testBase}?model=${model.id}`} className={buttonClasses('primary', 'sm')}>
          Tester le modèle
        </Link>
      </div>
    </Card>
  );
}
