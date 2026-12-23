import { endpoints } from '@/config/api';
import { demoTransactions, demoWallet } from '@/mocks/account';
import type { ServiceResult, Transaction, Wallet } from '@/types';
import { act, read, request, unavailable } from './api';

export function getWallet(): Promise<ServiceResult<Wallet>> {
  return read(
    () => request<Wallet>(endpoints.wallet.get),
    () => demoWallet,
  );
}

export function listTransactions(): Promise<ServiceResult<Transaction[]>> {
  return read(
    () => request<Transaction[]>(endpoints.transactions),
    () => demoTransactions,
  );
}

// Le paiement est entièrement géré par le backend. Le frontend n'envoie qu'un montant demandé
// et n'affiche jamais de succès sans confirmation du serveur.
// Aucun fournisseur de paiement n'est configuré côté backend : les crédits sont ajoutés par un
// administrateur. Cette action n'a donc pas de route et n'affiche jamais de faux succès.
export interface TopUpResult {
  checkout_url?: string;
  transaction_id?: string;
}

export function requestTopUp(amount: number, method: string): Promise<TopUpResult> {
  void amount;
  void method;
  return act<TopUpResult>(async () =>
    unavailable(
      "Le paiement en ligne n'est pas encore disponible. Les crédits sont ajoutés par un administrateur.",
    ),
  );
}
