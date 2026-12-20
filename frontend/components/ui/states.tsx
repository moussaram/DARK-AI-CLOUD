import type { ReactNode } from 'react';
import { AlertTriangle, FlaskConical, Inbox, type LucideIcon } from 'lucide-react';
import type { DataSource } from '@/types';
import { cn } from '@/lib/utils';
import { Badge } from './badge';
import { Button } from './button';

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn('animate-pulse rounded-lg bg-ink-700/70', className)} aria-hidden />;
}

export function CardGridSkeleton({ count = 4 }: { count?: number }) {
  return (
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4" aria-busy="true" aria-label="Chargement">
      {Array.from({ length: count }, (_, i) => (
        <Skeleton key={i} className="h-28" />
      ))}
    </div>
  );
}

export function EmptyState({
  icon: Icon = Inbox,
  title,
  description,
  action,
}: {
  icon?: LucideIcon;
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 px-6 py-12 text-center">
      <div className="rounded-full border border-ink-500 bg-ink-700 p-3 text-slate-400">
        <Icon className="h-6 w-6" aria-hidden />
      </div>
      <div>
        <p className="text-sm font-semibold text-white">{title}</p>
        {description && <p className="mt-1 max-w-sm text-sm text-slate-400">{description}</p>}
      </div>
      {action}
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div
      role="alert"
      className="flex flex-col items-center gap-3 rounded-xl border border-red-500/30 bg-red-500/5 px-6 py-10 text-center"
    >
      <AlertTriangle className="h-7 w-7 text-red-400" aria-hidden />
      <div>
        <p className="text-sm font-semibold text-white">Impossible de charger les données</p>
        <p className="mt-1 text-sm text-slate-400">{message}</p>
      </div>
      {onRetry && (
        <Button variant="secondary" size="sm" onClick={onRetry}>
          Réessayer
        </Button>
      )}
    </div>
  );
}

export function SourceBadge({ source }: { source: DataSource | null }) {
  if (source === 'demo')
    return (
      <Badge tone="amber">
        <FlaskConical className="h-3 w-3" aria-hidden /> Données de démonstration
      </Badge>
    );
  if (source === 'backend') return <Badge tone="green">Données du backend</Badge>;
  return null;
}

export function Notice({
  tone = 'info',
  title,
  children,
}: {
  tone?: 'info' | 'warning' | 'error' | 'success';
  title?: string;
  children: ReactNode;
}) {
  const styles = {
    info: 'border-blue-500/30 bg-blue-500/5 text-blue-100',
    warning: 'border-amber-500/30 bg-amber-500/5 text-amber-100',
    error: 'border-red-500/30 bg-red-500/5 text-red-100',
    success: 'border-emerald-500/30 bg-emerald-500/5 text-emerald-100',
  } as const;
  return (
    <div role={tone === 'error' ? 'alert' : 'note'} className={cn('rounded-lg border px-4 py-3 text-sm', styles[tone])}>
      {title && <p className="font-semibold">{title}</p>}
      <div className={cn('leading-relaxed text-slate-300', title && 'mt-1')}>{children}</div>
    </div>
  );
}

export function PageHeader({
  title,
  description,
  actions,
  source,
}: {
  title: string;
  description?: string;
  actions?: ReactNode;
  source?: DataSource | null;
}) {
  return (
    <div className="mb-6 flex flex-wrap items-start justify-between gap-4">
      <div className="min-w-0">
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="text-2xl font-semibold tracking-tight text-white">{title}</h1>
          <SourceBadge source={source ?? null} />
        </div>
        {description && <p className="mt-1 max-w-2xl text-sm text-slate-400">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}
