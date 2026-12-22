'use client';

import { Clock, Loader } from 'lucide-react';
import { useService } from '@/hooks/use-service';
import { getInfrastructure } from '@/services/admin';
import { EngineStatusBadge } from '@/components/admin/badges';
import { LineTrend, chartColors } from '@/components/charts/charts';
import { Card, CardBody, CardHeader } from '@/components/ui/card';
import { Progress } from '@/components/ui/progress';
import { CardGridSkeleton, ErrorState, Notice, PageHeader } from '@/components/ui/states';
import { StatCard } from '@/components/ui/stat-card';

export default function InfrastructurePage() {
  const { data, source, loading, error, reload } = useService(getInfrastructure, 'infrastructure');

  return (
    <div>
      <PageHeader title="Infrastructure" description="État des moteurs, des modèles et des ressources." source={source} />
      {source === 'demo' && (
        <div className="mb-6">
          <Notice tone="warning" title="Données de démonstration">
            Ces valeurs sont fictives et ne reflètent aucune infrastructure réelle.
          </Notice>
        </div>
      )}
      {loading && <CardGridSkeleton count={4} />}
      {error && <ErrorState message={error} onRetry={reload} />}
      {data && !error && (
        <div className="space-y-6">
          {data.resources ? (
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {(
              [
                ['CPU', data.resources.cpu],
                ['GPU', data.resources.gpu],
                ['Mémoire', data.resources.memory],
                ['Stockage', data.resources.storage],
              ] as [string, number][]
            ).map(([label, value]) => (
              <Card key={label} className="p-5">
                <p className="text-xs font-medium uppercase tracking-wide text-slate-400">{label}</p>
                <p className="mt-2 text-2xl font-semibold text-white">{value}%</p>
                <Progress value={value} label={`Utilisation ${label}`} className="mt-3" />
              </Card>
            ))}
          </div>
          ) : (
            <Notice tone="warning" title="Mesures système non disponibles">
              Le backend ne collecte pas encore l'utilisation CPU, GPU, mémoire et stockage.
            </Notice>
          )}

          {data.queue && (
          <div className="grid gap-4 sm:grid-cols-2">
            <StatCard label="Requêtes en attente" value={String(data.queue.pending)} icon={Clock} />
            <StatCard label="Générations en cours" value={String(data.queue.running)} icon={Loader} />
          </div>
          )}

          <div className="grid gap-6 xl:grid-cols-2">
            <Card>
              <CardHeader title="État des moteurs" />
              <CardBody>
                <ul className="divide-y divide-ink-600/70">
                  {data.engines.map((engine) => (
                    <li key={engine.id} className="flex items-center justify-between gap-4 py-3">
                      <div>
                        <p className="text-sm font-medium text-white">{engine.name}</p>
                        <p className="text-xs text-slate-500">{engine.detail}</p>
                      </div>
                      <EngineStatusBadge status={engine.status} />
                    </li>
                  ))}
                </ul>
              </CardBody>
            </Card>
            <Card>
              <CardHeader title="État des modèles" />
              <CardBody>
                <ul className="divide-y divide-ink-600/70">
                  {data.models.map((model) => (
                    <li key={model.id} className="flex items-center justify-between gap-4 py-3">
                      <div>
                        <p className="text-sm font-medium text-white">{model.name}</p>
                        <p className="text-xs text-slate-500">{model.engine}</p>
                      </div>
                      <EngineStatusBadge status={model.status} />
                    </li>
                  ))}
                </ul>
              </CardBody>
            </Card>
          </div>

          {data.history && (
          <Card>
            <CardHeader title="Utilisation CPU / GPU" description="Dernières 24 heures" />
            <CardBody>
              <LineTrend
                data={data.history}
                xKey="t"
                series={[
                  { key: 'cpu', label: 'CPU', color: chartColors.blue },
                  { key: 'gpu', label: 'GPU', color: chartColors.violet },
                ]}
              />
            </CardBody>
          </Card>
          )}
        </div>
      )}
    </div>
  );
}
