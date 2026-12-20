'use client';

import { useService } from '@/hooks/use-service';
import { formatCredits, formatDateTime } from '@/lib/utils';
import { listAdminTransactions } from '@/services/admin';
import type { AdminTransaction } from '@/types';
import { TransactionStatusBadge, TransactionTypeBadge } from '@/components/dashboard/badges';
import { Card } from '@/components/ui/card';
import { DataTable, type Column } from '@/components/ui/data-table';
import { ErrorState, PageHeader, Skeleton } from '@/components/ui/states';

const columns: Column<AdminTransaction>[] = [
  { key: 'id', header: 'Transaction', render: (t) => <span className="font-mono text-xs">{t.id}</span> },
  { key: 'user', header: 'Utilisateur', render: (t) => t.user },
  { key: 'date', header: 'Date', sortValue: (t) => t.date, render: (t) => formatDateTime(t.date) },
  { key: 'type', header: 'Type', render: (t) => <TransactionTypeBadge type={t.type} /> },
  { key: 'amount', header: 'Montant', sortValue: (t) => t.amount, render: (t) => formatCredits(t.amount) },
  { key: 'status', header: 'Statut', render: (t) => <TransactionStatusBadge status={t.status} /> },
  { key: 'detail', header: 'Détail', render: (t) => t.detail },
];

export default function AdminTransactionsPage() {
  const { data, source, loading, error, reload } = useService(listAdminTransactions, 'admin-transactions');
  return (
    <div>
      <PageHeader title="Transactions" description="Toutes les opérations de la plateforme." source={source} />
      {loading && <Skeleton className="h-72" />}
      {error && <ErrorState message={error} onRetry={reload} />}
      {data && !error && (
        <Card>
          <DataTable
            caption="Transactions de la plateforme"
            rows={data}
            columns={columns}
            searchText={(t) => `${t.id} ${t.user} ${t.detail}`}
            searchPlaceholder="Rechercher une transaction ou un utilisateur…"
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
          />
        </Card>
      )}
    </div>
  );
}
