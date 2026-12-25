import { providerEndpoints } from '@/config/api';
import type { InferenceProvider, ProviderCreatePayload, ProviderKind, ProviderTestResult, ServiceResult } from '@/types';
import { act, request } from './api';

// Toujours le backend : un fournisseur de démonstration serait une fausse infrastructure.
export async function listProviders(): Promise<ServiceResult<InferenceProvider[]>> {
  return { data: await request<InferenceProvider[]>(providerEndpoints.list), source: 'backend' };
}

export const listProviderKinds = () => request<ProviderKind[]>(providerEndpoints.kinds);

export const createProvider = (payload: ProviderCreatePayload) =>
  act(() => request<InferenceProvider>(providerEndpoints.list, { method: 'POST', json: payload }));

export const updateProvider = (slug: string, patch: { enabled?: boolean; name?: string; hardware?: Record<string, unknown> }) =>
  act(() => request<InferenceProvider>(providerEndpoints.one(slug), { method: 'PATCH', json: patch }));

export const deleteProvider = (slug: string) =>
  act(() => request<void>(providerEndpoints.one(slug), { method: 'DELETE' }));

export const testProvider = (slug: string) =>
  act(() => request<ProviderTestResult>(providerEndpoints.test(slug), { method: 'POST', timeoutMs: 60_000 }));

export const linkProviderModel = (slug: string, modelSlug: string, remoteName?: string) =>
  act(() =>
    request<InferenceProvider>(providerEndpoints.models(slug), {
      method: 'PUT',
      json: { modelSlug, remoteName: remoteName || null },
    }),
  );

export const unlinkProviderModel = (slug: string, modelSlug: string) =>
  act(() => request<InferenceProvider>(providerEndpoints.model(slug, modelSlug), { method: 'DELETE' }));
