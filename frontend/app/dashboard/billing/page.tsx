'use client';

import { useState } from 'react';
import { useService } from '@/hooks/use-service';
import { formatCredits, formatDateTime } from '@/lib/utils';
import { listTransactions } from '@/services/billing';
import type { Transaction } from '@/types';
import { TransactionStatusBadge, TransactionTypeBadge } from '@/components/dashboard/badges';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { DataTable, type Column } from '@/components/ui/data-table';
import { Modal } from '@/components/ui/modal';
import { ErrorState, PageHeader, Skeleton } from '@/components/ui/states';

export default function BillingPage() {
  const { data, source, loading, error, reload } = useService(listTransactions, 'billing');
  const [selected, setSelected] = useState<Transaction | null>(null);

  const columns: Column<Transaction>[] = [
    { key: 'id', header: 'Transaction', render: (t) => <span className="font-mono text-xs">{t.id}</span> },
    { key: 'date', header: 'Date', render: (t) => formatDateTime(t.date), sortValue: (t) => t.date },
    { key: 'type', header: 'Opération', render: (t) => <TransactionTypeBadge type={t.type} /> },
    {
      key: 'amount',
      header: 'Montant',
      render: (t) => formatCredits(t.amount),
      sortValue: (t) => t.amount,
    },
    { key: 'status', header: 'Statut', render: (t) => <TransactionStatusBadge status={t.status} /> },
    {
      key: 'detail',
      header: 'Détail',
      render: (t) => (
        <Button variant="ghost" size="sm" onClick={() => setSelected(t)}>
          Voir
        </Button>
      ),
    },
  ];

  const details: [string, string][] = selected
    ? [
        ['Identifiant', selected.id],
        ['Date', formatDateTime(selected.date)],
        ['Type', selected.type === 'credit' ? 'Crédit' : selected.type === 'refund' ? 'Remboursement' : 'Débit'],
        ['Montant', formatCredits(selected.amount)],
        ['Statut', selected.status === 'completed' ? 'Terminée' : selected.status === 'pending' ? 'En attente' : 'Échouée'],
        ['Description', selected.detail],
      ]
    : [];

  return (
    <div>
      <PageHeader title="Billing History" description="Toutes vos opérations de crédit et de débit." source={source} />

      {loading && <Skeleton className="h-72" />}
      {error && <ErrorState message={error} onRetry={reload} />}
      {data && !error && (
        <Card>
          <DataTable
            caption="Historique de facturation"
            rows={data}
            columns={columns}
            searchText={(t) => `${t.id} ${t.detail}`}
            searchPlaceholder="Rechercher une transaction…"
            filters={[
              {
                label: 'Type',
                options: [
                  { value: 'credit', label: 'Crédit' },
                  { value: 'debit', label: 'Débit' },
                  { value: 'refund', label: 'Remboursement' },
                ],
                match: (t, v) => t.type === v,
              },
              {
                label: 'Statut',
                options: [
                  { value: 'completed', label: 'Terminée' },
                  { value: 'pending', label: 'En attente' },
                  { value: 'failed', label: 'Échouée' },
                ],
                match: (t, v) => t.status === v,
              },
            ]}
            pageSize={10}
            emptyTitle="Aucune transaction"
          />
        </Card>
      )}

      <Modal
        open={Boolean(selected)}
        onClose={() => setSelected(null)}
        title="Détail de la transaction"
        footer={<Button variant="secondary" onClick={() => setSelected(null)}>Fermer</Button>}
      >
        <dl className="space-y-3 text-sm">
          {details.map(([label, value]) => (
            <div key={label} className="flex justify-between gap-4 border-b border-ink-600/60 pb-2">
              <dt className="text-slate-400">{label}</dt>
              <dd className="break-all text-right text-slate-100">{value}</dd>
            </div>
          ))}
        </dl>
      </Modal>
    </div>
  );
}
