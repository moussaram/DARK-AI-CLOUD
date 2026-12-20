import { endpoints } from '@/config/api';
import { demoTransactions, demoWallet } from '@/mocks/account';
import type { ServiceResult, Transaction, Wallet } from '@/types';
import { act, read, request } from './api';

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
export function requestTopUp(amount: number, method: string) {
  return act(() =>
    request<{ checkout_url?: string; transaction_id: string }>(endpoints.wallet.topUp, {
      method: 'POST',
      json: { amount, method },
    }),
  );
}
