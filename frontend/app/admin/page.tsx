'use client';

import { Activity, Boxes, Coins, UserCheck, Users } from 'lucide-react';
import { useService } from '@/hooks/use-service';
import { formatCredits, formatDateTime, formatNumber } from '@/lib/utils';
import { getAdminOverview } from '@/services/admin';
import { BarTrend, chartColors } from '@/components/charts/charts';
import { Card, CardBody, CardHeader } from '@/components/ui/card';
import { Progress } from '@/components/ui/progress';
import { CardGridSkeleton, ErrorState, PageHeader } from '@/components/ui/states';
import { StatCard } from '@/components/ui/stat-card';

export default function AdminOverviewPage() {
  const { data, source, loading, error, reload } = useService(getAdminOverview, 'admin-overview');

  return (
    <div>
      <PageHeader title="Overview" description="Vue d'ensemble de la plateforme." source={source} />
      {loading && <CardGridSkeleton count={5} />}
      {error && <ErrorState message={error} onRetry={reload} />}
      {data && !error && (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
            <StatCard label="Utilisateurs" value={formatNumber(data.users)} icon={Users} />
            <StatCard label="Utilisateurs actifs" value={formatNumber(data.activeUsers)} icon={UserCheck} />
            <StatCard label="Modèles enregistrés" value={formatNumber(data.models)} icon={Boxes} />
            <StatCard label="Requêtes" value={formatNumber(data.requests)} icon={Activity} />
            <StatCard label="Revenus" value={formatCredits(data.revenue)} hint="Crédits consommés" icon={Coins} />
          </div>

          <div className="grid gap-6 xl:grid-cols-3">
            <Card className="xl:col-span-2">
              <CardHeader title="Revenus" description="Crédits consommés par mois" />
              <CardBody>
                <BarTrend
                  data={data.revenueSeries}
                  xKey="month"
                  series={[{ key: 'revenue', label: 'Revenus (cr.)', color: chartColors.blue }]}
                />
              </CardBody>
            </Card>
            <Card>
              <CardHeader title="Consommation des ressources" />
              <CardBody className="space-y-4">
                {data.resources.map((r) => (
                  <div key={r.label}>
                    <div className="mb-1.5 flex justify-between text-sm">
                      <span className="text-slate-300">{r.label}</span>
                      <span className="text-slate-400">{r.value}%</span>
                    </div>
                    <Progress value={r.value} label={r.label} />
                  </div>
                ))}
              </CardBody>
            </Card>
          </div>

          <Card>
            <CardHeader title="Activité récente" />
            <CardBody>
              <ul className="divide-y divide-ink-600/70">
                {data.activity.map((item) => (
                  <li key={item.id} className="flex items-center justify-between gap-4 py-2.5 text-sm">
                    <span className="text-slate-200">{item.text}</span>
                    <span className="shrink-0 text-xs text-slate-500">{formatDateTime(item.date)}</span>
                  </li>
                ))}
              </ul>
            </CardBody>
          </Card>
        </div>
      )}
    </div>
  );
}
