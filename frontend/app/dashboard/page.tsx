'use client';

import Link from 'next/link';
import { Activity, Boxes, KeyRound, Plus, Wallet as WalletIcon, Zap } from 'lucide-react';
import { useService } from '@/hooks/use-service';
import { formatCredits, formatDateTime, formatNumber, formatShortDay } from '@/lib/utils';
import { getWallet } from '@/services/billing';
import { getUsage, listRecentRequests } from '@/services/usage';
import type { RecentRequest } from '@/types';
import { AreaTrend, BarTrend, chartColors } from '@/components/charts/charts';
import { RequestStatusBadge } from '@/components/dashboard/badges';
import { CategoryBadge } from '@/components/models/category';
import { buttonClasses } from '@/components/ui/button';
import { Card, CardBody, CardHeader } from '@/components/ui/card';
import { DataTable, type Column } from '@/components/ui/data-table';
import { CardGridSkeleton, EmptyState, ErrorState, PageHeader, Skeleton } from '@/components/ui/states';
import { StatCard } from '@/components/ui/stat-card';

const requestColumns: Column<RecentRequest>[] = [
  { key: 'date', header: 'Date', render: (r) => formatDateTime(r.date), sortValue: (r) => r.date },
  { key: 'model', header: 'Modèle', render: (r) => <span className="font-mono text-xs">{r.model}</span> },
  { key: 'category', header: 'Catégorie', render: (r) => <CategoryBadge category={r.category} /> },
  { key: 'tokens', header: 'Tokens', render: (r) => (r.tokens === null ? '—' : formatNumber(r.tokens)) },
  { key: 'cost', header: 'Coût', render: (r) => formatCredits(r.cost), sortValue: (r) => r.cost },
  { key: 'status', header: 'Statut', render: (r) => <RequestStatusBadge status={r.status} /> },
];

export default function OverviewPage() {
  const wallet = useService(getWallet, 'wallet');
  const usage = useService(() => getUsage(30), 'usage-30');
  const requests = useService(listRecentRequests, 'recent');

  const loading = wallet.loading || usage.loading;
  const error = wallet.error ?? usage.error;
  const recentModels = Array.from(new Set((requests.data ?? []).map((r) => r.model))).slice(0, 6);

  return (
    <div>
      <PageHeader
        title="Vue d'ensemble"
        description="Résumé de votre consommation sur les 30 derniers jours."
        source={usage.source}
        actions={
          <>
            <Link href="/dashboard/api-keys" className={buttonClasses('secondary')}>
              <KeyRound className="h-4 w-4" aria-hidden /> Générer une API Key
            </Link>
            <Link href="/dashboard/wallet" className={buttonClasses('primary')}>
              <Plus className="h-4 w-4" aria-hidden /> Recharger le portefeuille
            </Link>
          </>
        }
      />

      {loading && <CardGridSkeleton />}
      {error && <ErrorState message={error} onRetry={() => { wallet.reload(); usage.reload(); }} />}

      {!loading && !error && wallet.data && usage.data && (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard label="Solde disponible" value={formatCredits(wallet.data.balance)} icon={WalletIcon} />
            <StatCard label="Consommation totale" value={formatCredits(usage.data.summary.totalCost)} hint="30 derniers jours" icon={Zap} />
            <StatCard label="Requêtes API" value={formatNumber(usage.data.summary.totalRequests)} hint="30 derniers jours" icon={Activity} />
            <StatCard label="Modèles utilisés" value={String(usage.data.summary.modelsUsed)} icon={Boxes} />
          </div>

          <div className="grid gap-6 xl:grid-cols-2">
            <Card>
              <CardHeader title="Consommation" description="Coût quotidien en crédits" />
              <CardBody>
                <AreaTrend
                  data={usage.data.series}
                  xKey="date"
                  xFormatter={formatShortDay}
                  series={[{ key: 'cost', label: 'Coût (cr.)', color: chartColors.blue }]}
                />
              </CardBody>
            </Card>
            <Card>
              <CardHeader title="Utilisation quotidienne" description="Nombre de requêtes par jour" />
              <CardBody>
                <BarTrend
                  data={usage.data.series}
                  xKey="date"
                  xFormatter={formatShortDay}
                  series={[{ key: 'requests', label: 'Requêtes', color: chartColors.violet }]}
                />
              </CardBody>
            </Card>
          </div>

          <div className="grid gap-6 xl:grid-cols-3">
            <Card className="xl:col-span-2">
              <CardHeader title="Dernières requêtes" />
              {requests.loading ? (
                <CardBody>
                  <Skeleton className="h-40" />
                </CardBody>
              ) : requests.error ? (
                <CardBody>
                  <ErrorState message={requests.error} onRetry={requests.reload} />
                </CardBody>
              ) : (
                <DataTable
                  caption="Dernières requêtes API"
                  rows={requests.data ?? []}
                  columns={requestColumns}
                  pageSize={5}
                  emptyTitle="Aucune requête"
                  emptyDescription="Vos requêtes API apparaîtront ici dès votre première utilisation."
                />
              )}
            </Card>
            <Card>
              <CardHeader title="Modèles récemment utilisés" />
              <CardBody>
                {recentModels.length === 0 ? (
                  <EmptyState title="Aucun modèle utilisé" description="Testez un modèle depuis le catalogue." />
                ) : (
                  <ul className="space-y-2">
                    {recentModels.map((model) => (
                      <li key={model}>
                        <Link
                          href={`/dashboard/models/${model}`}
                          className="flex items-center justify-between rounded-lg border border-ink-600 px-3 py-2.5 text-sm hover:border-ink-500 hover:bg-ink-700/40"
                        >
                          <span className="font-mono text-xs text-slate-200">{model}</span>
                          <span className="text-xs text-blue-300">Voir</span>
                        </Link>
                      </li>
                    ))}
                  </ul>
                )}
              </CardBody>
            </Card>
          </div>
        </div>
      )}
    </div>
  );
}
