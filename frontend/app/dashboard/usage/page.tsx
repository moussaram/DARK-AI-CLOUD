'use client';

import { useState } from 'react';
import { Activity, Boxes, Clapperboard, Coins, Cpu, ImageIcon } from 'lucide-react';
import { categoryMeta } from '@/config/site';
import { useService } from '@/hooks/use-service';
import { formatCompact, formatCredits, formatNumber, formatShortDay } from '@/lib/utils';
import { getUsage, type UsagePeriod } from '@/services/usage';
import type { ModelCategory } from '@/types';
import { AreaTrend, BarTrend, Donut, chartColors } from '@/components/charts/charts';
import { Card, CardBody, CardHeader } from '@/components/ui/card';
import { Segmented } from '@/components/ui/segmented';
import { CardGridSkeleton, ErrorState, PageHeader, Skeleton } from '@/components/ui/states';
import { StatCard } from '@/components/ui/stat-card';

const periods: { value: UsagePeriod; label: string }[] = [
  { value: 7, label: '7 jours' },
  { value: 30, label: '30 jours' },
  { value: 90, label: '90 jours' },
];

const categoryColors: Record<ModelCategory, string> = {
  text: chartColors.blue,
  code: chartColors.violet,
  image: chartColors.cyan,
  video: chartColors.pink,
};

export default function UsagePage() {
  const [period, setPeriod] = useState<UsagePeriod>(30);
  const { data, source, loading, error, reload } = useService(() => getUsage(period), `usage-${period}`);

  return (
    <div>
      <PageHeader
        title="Usage & Analytics"
        description="Suivez votre consommation par période, par modèle et par catégorie."
        source={source}
        actions={<Segmented value={period} onChange={setPeriod} options={periods} label="Période" />}
      />

      {loading && !data && (
        <>
          <CardGridSkeleton count={6} />
          <Skeleton className="mt-6 h-72" />
        </>
      )}
      {error && <ErrorState message={error} onRetry={reload} />}

      {data && !error && (
        <div className={loading ? 'space-y-6 opacity-60 transition' : 'space-y-6 transition'} aria-busy={loading}>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            <StatCard label="Coût total" value={formatCredits(data.summary.totalCost)} icon={Coins} />
            <StatCard label="Requêtes" value={formatNumber(data.summary.totalRequests)} icon={Activity} />
            <StatCard label="Tokens utilisés" value={formatCompact(data.summary.totalTokens)} icon={Cpu} />
            <StatCard label="Images générées" value={formatNumber(data.summary.images)} icon={ImageIcon} />
            <StatCard label="Vidéos générées" value={formatNumber(data.summary.videos)} icon={Clapperboard} />
            <StatCard label="Modèles utilisés" value={String(data.summary.modelsUsed)} icon={Boxes} />
          </div>

          <div className="grid gap-6 xl:grid-cols-2">
            <Card>
              <CardHeader title="Consommation quotidienne" description="Coût en crédits par jour" />
              <CardBody>
                <AreaTrend
                  data={data.series}
                  xKey="date"
                  xFormatter={formatShortDay}
                  series={[{ key: 'cost', label: 'Coût (cr.)', color: chartColors.blue }]}
                />
              </CardBody>
            </Card>
            <Card>
              <CardHeader title="Consommation mensuelle" description="Coût en crédits par mois" />
              <CardBody>
                <BarTrend
                  data={data.monthly}
                  xKey="month"
                  series={[{ key: 'cost', label: 'Coût (cr.)', color: chartColors.violet }]}
                />
              </CardBody>
            </Card>
            <Card>
              <CardHeader title="Requêtes par modèle" />
              <CardBody>
                <BarTrend
                  data={data.byModel}
                  xKey="model"
                  series={[{ key: 'requests', label: 'Requêtes', color: chartColors.cyan }]}
                />
              </CardBody>
            </Card>
            <Card>
              <CardHeader title="Répartition par catégorie" description="Part du coût total" />
              <CardBody>
                <Donut
                  data={data.byCategory.map((c) => ({
                    name: categoryMeta[c.category].label,
                    value: c.value,
                    color: categoryColors[c.category],
                  }))}
                />
              </CardBody>
            </Card>
          </div>
        </div>
      )}
    </div>
  );
}
