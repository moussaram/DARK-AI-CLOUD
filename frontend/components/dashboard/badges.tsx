import type { RecentRequest, TransactionStatus, TransactionType } from '@/types';
import { Badge } from '@/components/ui/badge';

export function TransactionStatusBadge({ status }: { status: TransactionStatus }) {
  if (status === 'completed') return <Badge tone="green">Terminée</Badge>;
  if (status === 'pending') return <Badge tone="amber">En attente</Badge>;
  return <Badge tone="red">Échouée</Badge>;
}

export function TransactionTypeBadge({ type }: { type: TransactionType }) {
  if (type === 'credit') return <Badge tone="blue">Crédit</Badge>;
  if (type === 'refund') return <Badge tone="violet">Remboursement</Badge>;
  return <Badge>Débit</Badge>;
}

export function RequestStatusBadge({ status }: { status: RecentRequest['status'] }) {
  return status === 'success' ? <Badge tone="green">Succès</Badge> : <Badge tone="red">Erreur</Badge>;
}
