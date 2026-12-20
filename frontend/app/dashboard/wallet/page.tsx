'use client';

import { useState, type FormEvent } from 'react';
import { Clock, Plus, Wallet as WalletIcon } from 'lucide-react';
import { useService } from '@/hooks/use-service';
import { reportActionError } from '@/lib/notify';
import { cn, formatCredits, formatDateTime } from '@/lib/utils';
import { getWallet, listTransactions, requestTopUp } from '@/services/billing';
import type { Transaction } from '@/types';
import { TransactionStatusBadge, TransactionTypeBadge } from '@/components/dashboard/badges';
import { Button } from '@/components/ui/button';
import { Card, CardBody, CardHeader } from '@/components/ui/card';
import { DataTable, type Column } from '@/components/ui/data-table';
import { Field, Input, Select } from '@/components/ui/form';
import { Modal } from '@/components/ui/modal';
import { Segmented } from '@/components/ui/segmented';
import { CardGridSkeleton, ErrorState, Notice, PageHeader, Skeleton } from '@/components/ui/states';
import { StatCard } from '@/components/ui/stat-card';
import { useToast } from '@/components/ui/toast';

type View = 'credits' | 'debits' | 'pending';

const presets = [500, 1000, 2500, 5000];

const columns: Column<Transaction>[] = [
  { key: 'id', header: 'Opération', render: (t) => <span className="font-mono text-xs">{t.id}</span> },
  { key: 'date', header: 'Date', render: (t) => formatDateTime(t.date), sortValue: (t) => t.date },
  { key: 'type', header: 'Type', render: (t) => <TransactionTypeBadge type={t.type} /> },
  {
    key: 'amount',
    header: 'Montant',
    sortValue: (t) => t.amount,
    render: (t) => (
      <span className={cn('font-medium', t.type === 'debit' ? 'text-slate-200' : 'text-emerald-300')}>
        {t.type === 'debit' ? '−' : '+'}
        {formatCredits(t.amount)}
      </span>
    ),
  },
  { key: 'status', header: 'Statut', render: (t) => <TransactionStatusBadge status={t.status} /> },
  { key: 'detail', header: 'Détail', render: (t) => t.detail },
];

export default function WalletPage() {
  const wallet = useService(getWallet, 'wallet');
  const tx = useService(listTransactions, 'transactions');
  const { push } = useToast();

  const [view, setView] = useState<View>('credits');
  const [open, setOpen] = useState(false);
  const [amount, setAmount] = useState('1000');
  const [amountError, setAmountError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const rows = (tx.data ?? []).filter((t) => {
    if (view === 'pending') return t.status === 'pending';
    if (view === 'credits') return t.type === 'credit' || t.type === 'refund';
    return t.type === 'debit';
  });

  const onTopUp = async (event: FormEvent) => {
    event.preventDefault();
    const value = Number(amount);
    if (!Number.isFinite(value) || value < 100) {
      setAmountError('Indiquez un montant d\'au moins 100 crédits.');
      return;
    }
    setAmountError(null);
    setSubmitting(true);
    try {
      const result = await requestTopUp(value, 'default');
      if (result.checkout_url) window.location.assign(result.checkout_url);
      else push({ title: 'Demande de recharge envoyée', description: result.transaction_id, variant: 'success' });
      setOpen(false);
    } catch (e) {
      reportActionError(push, e, 'Recharge du portefeuille');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div>
      <PageHeader
        title="Wallet"
        description="Votre solde en crédits et l'historique de vos opérations."
        source={wallet.source}
        actions={
          <Button onClick={() => setOpen(true)}>
            <Plus className="h-4 w-4" aria-hidden /> Recharger
          </Button>
        }
      />

      {wallet.loading && <CardGridSkeleton count={2} />}
      {wallet.error && <ErrorState message={wallet.error} onRetry={wallet.reload} />}
      {wallet.data && (
        <div className="grid gap-4 sm:grid-cols-2">
          <StatCard label="Solde disponible" value={formatCredits(wallet.data.balance)} icon={WalletIcon} />
          <StatCard
            label="Transactions en attente"
            value={formatCredits(wallet.data.pending)}
            hint="Non encore créditées"
            icon={Clock}
          />
        </div>
      )}

      <Card className="mt-6">
        <CardHeader
          title="Historique"
          action={
            <Segmented
              value={view}
              onChange={setView}
              label="Type d'opérations"
              options={[
                { value: 'credits', label: 'Crédits' },
                { value: 'debits', label: 'Débits' },
                { value: 'pending', label: 'En attente' },
              ]}
            />
          }
        />
        {tx.loading ? (
          <CardBody>
            <Skeleton className="h-48" />
          </CardBody>
        ) : tx.error ? (
          <CardBody>
            <ErrorState message={tx.error} onRetry={tx.reload} />
          </CardBody>
        ) : (
          <DataTable
            key={view}
            caption="Historique du portefeuille"
            rows={rows}
            columns={columns}
            pageSize={8}
            emptyTitle="Aucune opération"
            emptyDescription="Aucune opération ne correspond à cette vue."
          />
        )}
      </Card>

      <Modal
        open={open}
        onClose={() => setOpen(false)}
        title="Recharger le portefeuille"
        description="Choisissez le montant en crédits à ajouter."
        footer={
          <>
            <Button variant="secondary" onClick={() => setOpen(false)}>
              Annuler
            </Button>
            <Button type="submit" form="topup-form" loading={submitting}>
              Continuer
            </Button>
          </>
        }
      >
        <form id="topup-form" onSubmit={onTopUp} noValidate className="space-y-4">
          <div className="grid grid-cols-4 gap-2">
            {presets.map((p) => (
              <button
                key={p}
                type="button"
                onClick={() => {
                  setAmount(String(p));
                  setAmountError(null);
                }}
                className={cn(
                  'rounded-lg border px-2 py-2 text-sm font-medium transition',
                  Number(amount) === p
                    ? 'border-blue-500 bg-blue-500/10 text-white'
                    : 'border-ink-500 text-slate-300 hover:border-ink-500 hover:bg-ink-700',
                )}
              >
                {p}
              </button>
            ))}
          </div>
          <Field label="Montant (crédits)" htmlFor="topup-amount" error={amountError}>
            <Input
              id="topup-amount"
              type="number"
              inputMode="numeric"
              min={100}
              step={50}
              value={amount}
              onChange={(e) => {
                setAmount(e.target.value);
                setAmountError(null);
              }}
              invalid={Boolean(amountError)}
            />
          </Field>
          <Field label="Moyen de paiement" htmlFor="topup-method" hint="Les moyens de paiement seront fournis par le backend.">
            <Select id="topup-method" disabled value="">
              <option value="">Aucun moyen de paiement disponible</option>
            </Select>
          </Field>
          <Notice tone="warning">
            Aucun paiement n'est traité par cette interface. La recharge sera confirmée uniquement par le backend.
          </Notice>
        </form>
      </Modal>
    </div>
  );
}
