'use client';

import { useState } from 'react';
import { Activity, Coins, Cpu } from 'lucide-react';
import { useService } from '@/hooks/use-service';
import { formatCompact, formatCredits, formatNumber, formatShortDay } from '@/lib/utils';
import { listAdminUsers } from '@/services/admin';
import { getUsage, type UsagePeriod } from '@/services/usage';
import type { AdminUser } from '@/types';
import { AreaTrend, BarTrend, chartColors } from '@/components/charts/charts';
import { Card, CardBody, CardHeader } from '@/components/ui/card';
import { DataTable, type Column } from '@/components/ui/data-table';
import { Segmented } from '@/components/ui/segmented';
import { CardGridSkeleton, ErrorState, PageHeader, Skeleton } from '@/components/ui/states';
import { StatCard } from '@/components/ui/stat-card';

const columns: Column<AdminUser>[] = [
  { key: 'name', header: 'Utilisateur', sortValue: (u) => u.name, render: (u) => <div><p className="text-white">{u.name}</p><p className="text-xs text-slate-500">{u.email}</p></div> },
  { key: 'requests', header: 'Requêtes', sortValue: (u) => u.requests, render: (u) => formatNumber(u.requests) },
  { key: 'balance', header: 'Solde', sortValue: (u) => u.balance, render: (u) => formatCredits(u.balance) },
];

export default function AdminUsagePage() {
  const [period, setPeriod] = useState<UsagePeriod>(30);
  const usage = useService(() => getUsage(period), `admin-usage-${period}`);
  const users = useService(listAdminUsers, 'admin-usage-users');

  const ranked = [...(users.data ?? [])].sort((a, b) => b.requests - a.requests);

  return (
    <div>
      <PageHeader
        title="API Usage"
        description="Consommation globale de l'API."
        source={usage.source}
        actions={
          <Segmented
            value={period}
            onChange={setPeriod}
            label="Période"
            options={[
              { value: 7, label: '7 jours' },
              { value: 30, label: '30 jours' },
              { value: 90, label: '90 jours' },
            ]}
          />
        }
      />
      {usage.loading && !usage.data && <CardGridSkeleton count={3} />}
      {usage.error && <ErrorState message={usage.error} onRetry={usage.reload} />}
      {usage.data && !usage.error && (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-3">
            <StatCard label="Requêtes" value={formatNumber(usage.data.summary.totalRequests)} icon={Activity} />
            <StatCard label="Tokens" value={formatCompact(usage.data.summary.totalTokens)} icon={Cpu} />
            <StatCard label="Coût total" value={formatCredits(usage.data.summary.totalCost)} icon={Coins} />
          </div>
          <div className="grid gap-6 xl:grid-cols-2">
            <Card>
              <CardHeader title="Requêtes par jour" />
              <CardBody>
                <AreaTrend data={usage.data.series} xKey="date" xFormatter={formatShortDay} series={[{ key: 'requests', label: 'Requêtes', color: chartColors.blue }]} />
              </CardBody>
            </Card>
            <Card>
              <CardHeader title="Requêtes par modèle" />
              <CardBody>
                <BarTrend data={usage.data.byModel} xKey="model" series={[{ key: 'requests', label: 'Requêtes', color: chartColors.violet }]} />
              </CardBody>
            </Card>
          </div>
        </div>
      )}

      <Card className="mt-6">
        <CardHeader title="Utilisateurs les plus actifs" />
        {users.loading ? (
          <CardBody><Skeleton className="h-40" /></CardBody>
        ) : users.error ? (
          <CardBody><ErrorState message={users.error} onRetry={users.reload} /></CardBody>
        ) : (
          <DataTable caption="Utilisateurs par nombre de requêtes" rows={ranked} columns={columns} pageSize={6} />
        )}
      </Card>
    </div>
  );
}
