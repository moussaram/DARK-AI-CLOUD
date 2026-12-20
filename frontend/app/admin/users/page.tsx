'use client';

import { useState } from 'react';
import { useService } from '@/hooks/use-service';
import { reportActionError } from '@/lib/notify';
import { formatCredits, formatDate, formatNumber } from '@/lib/utils';
import { listAdminUsers, setUserStatus } from '@/services/admin';
import type { AdminUser } from '@/types';
import { AccountStatusBadge } from '@/components/admin/badges';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { DataTable, type Column } from '@/components/ui/data-table';
import { Modal } from '@/components/ui/modal';
import { ErrorState, PageHeader, Skeleton } from '@/components/ui/states';
import { useToast } from '@/components/ui/toast';

export default function AdminUsersPage() {
  const { data, source, loading, error, reload } = useService(listAdminUsers, 'admin-users');
  const { push } = useToast();
  const [viewing, setViewing] = useState<AdminUser | null>(null);
  const [toggling, setToggling] = useState<AdminUser | null>(null);
  const [busy, setBusy] = useState(false);

  const confirmToggle = async () => {
    if (!toggling) return;
    const next = toggling.status === 'active' ? 'suspended' : 'active';
    setBusy(true);
    try {
      await setUserStatus(toggling.id, next);
      push({ title: next === 'suspended' ? 'Compte suspendu' : 'Compte réactivé', description: toggling.email, variant: 'success' });
      setToggling(null);
      reload();
    } catch (e) {
      reportActionError(push, e, 'Changement de statut du compte');
    } finally {
      setBusy(false);
    }
  };

  const columns: Column<AdminUser>[] = [
    { key: 'name', header: 'Nom', sortValue: (u) => u.name, render: (u) => <span className="font-medium text-white">{u.name}</span> },
    { key: 'email', header: 'E-mail', render: (u) => u.email },
    { key: 'createdAt', header: 'Inscription', sortValue: (u) => u.createdAt, render: (u) => formatDate(u.createdAt) },
    { key: 'balance', header: 'Solde', sortValue: (u) => u.balance, render: (u) => formatCredits(u.balance) },
    { key: 'requests', header: 'Requêtes', sortValue: (u) => u.requests, render: (u) => formatNumber(u.requests) },
    { key: 'status', header: 'Statut', render: (u) => <AccountStatusBadge status={u.status} /> },
    {
      key: 'actions',
      header: 'Actions',
      render: (u) => (
        <div className="flex gap-2">
          <Button variant="secondary" size="sm" onClick={() => setViewing(u)}>Consulter</Button>
          <Button variant="secondary" size="sm" onClick={() => setToggling(u)}>
            {u.status === 'active' ? 'Suspendre' : 'Réactiver'}
          </Button>
        </div>
      ),
    },
  ];

  return (
    <div>
      <PageHeader title="Users" description="Gestion des comptes utilisateurs." source={source} />
      {loading && <Skeleton className="h-72" />}
      {error && <ErrorState message={error} onRetry={reload} />}
      {data && !error && (
        <Card>
          <DataTable
            caption="Utilisateurs"
            rows={data}
            columns={columns}
            searchText={(u) => `${u.name} ${u.email}`}
            searchPlaceholder="Rechercher un utilisateur…"
            filters={[
              {
                label: 'Statut',
                options: [
                  { value: 'active', label: 'Actif' },
                  { value: 'suspended', label: 'Suspendu' },
                ],
                match: (u, v) => u.status === v,
              },
            ]}
            pageSize={10}
          />
        </Card>
      )}

      <Modal
        open={Boolean(viewing)}
        onClose={() => setViewing(null)}
        title={viewing?.name ?? ''}
        footer={<Button variant="secondary" onClick={() => setViewing(null)}>Fermer</Button>}
      >
        {viewing && (
          <dl className="space-y-3 text-sm">
            {(
              [
                ['Identifiant', viewing.id],
                ['E-mail', viewing.email],
                ['Inscription', formatDate(viewing.createdAt)],
                ['Solde', formatCredits(viewing.balance)],
                ['Requêtes', formatNumber(viewing.requests)],
              ] as [string, string][]
            ).map(([label, value]) => (
              <div key={label} className="flex justify-between gap-4 border-b border-ink-600/60 pb-2">
                <dt className="text-slate-400">{label}</dt>
                <dd className="break-all text-right text-slate-100">{value}</dd>
              </div>
            ))}
          </dl>
        )}
      </Modal>

      <Modal
        open={Boolean(toggling)}
        onClose={() => setToggling(null)}
        title={toggling?.status === 'active' ? 'Suspendre ce compte ?' : 'Réactiver ce compte ?'}
        description={toggling?.email}
        footer={
          <>
            <Button variant="secondary" onClick={() => setToggling(null)}>Annuler</Button>
            <Button variant={toggling?.status === 'active' ? 'danger' : 'primary'} loading={busy} onClick={confirmToggle}>
              Confirmer
            </Button>
          </>
        }
      />
    </div>
  );
}
