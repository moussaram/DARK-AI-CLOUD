import { catalogEndpoints } from '@/config/api';
import type { CatalogEntry, ServiceResult } from '@/types';
import { ApiError, act, ensureAwake, request } from './api';

// Le catalogue lit toujours le backend (données officielles Hugging Face) : aucune fiche de démonstration n'existe,
// car une fausse caractéristique technique serait trompeuse.
// L'offre gratuite endort l'API après 15 min d'inactivité : le premier appel peut échouer ou être très long.
// On réessaie donc quelques fois avant d'afficher une erreur.
async function withRetry<T>(call: () => Promise<T>, attempts = 3): Promise<T> {
  let last: unknown;
  for (let i = 0; i < attempts; i += 1) {
    try {
      return await call();
    } catch (e) {
      last = e;
      const retryable = e instanceof ApiError && (e.status === 0 || e.status >= 502);
      if (!retryable || i === attempts - 1) break;
      await new Promise((resolve) => setTimeout(resolve, 4000));
    }
  }
  throw last;
}

export async function listCatalog(): Promise<ServiceResult<CatalogEntry[]>> {
  await ensureAwake();
  return { data: await withRetry(() => request<CatalogEntry[]>(catalogEndpoints.list, { timeoutMs: 60_000 })), source: 'backend' };
}

export async function getCatalogEntry(slug: string): Promise<ServiceResult<CatalogEntry>> {
  await ensureAwake();
  return { data: await withRetry(() => request<CatalogEntry>(catalogEndpoints.detail(slug), { timeoutMs: 60_000 })), source: 'backend' };
}

export async function listCatalogAdmin(): Promise<ServiceResult<CatalogEntry[]>> {
  return { data: await request<CatalogEntry[]>(catalogEndpoints.admin), source: 'backend' };
}

export interface SyncProgress {
  running: boolean;
  done: number;
  total: number;
}

export const startCatalogSync = () =>
  act(() => request<SyncProgress>(catalogEndpoints.adminSync, { method: 'POST' }));
export const getCatalogSyncStatus = () => request<SyncProgress>(catalogEndpoints.adminSyncStatus);

export const addCatalogEntry = (payload: { repo: string; category: string; family: string }) =>
  act(() => request<CatalogEntry>(catalogEndpoints.adminAdd, { method: 'POST', json: payload }));

export const registerCatalogEntry = (slug: string, engine: string) =>
  act(() => request<{ slug: string; status: string }>(catalogEndpoints.adminRegister(slug), { method: 'POST', json: { engine } }));
