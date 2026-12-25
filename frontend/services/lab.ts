import { labEndpoints } from '@/config/api';
import type {
  LabConversation,
  LabConversationDetail,
  LabDiagnostic,
  LabMessage,
  LabModel,
  LabModelTest,
  LabSendPayload,
  LabTestAllStatus,
  ServiceResult,
} from '@/types';
import { act, request } from './api';

// Le laboratoire lit toujours le backend : aucune donnée de démonstration (une fausse disponibilité serait trompeuse).
export async function listLabModels(): Promise<ServiceResult<LabModel[]>> {
  return { data: await request<LabModel[]>(labEndpoints.models), source: 'backend' };
}

export async function listConversations(): Promise<ServiceResult<LabConversation[]>> {
  return { data: await request<LabConversation[]>(labEndpoints.conversations), source: 'backend' };
}

export async function listHistory(): Promise<ServiceResult<LabMessage[]>> {
  return { data: await request<LabMessage[]>(labEndpoints.history), source: 'backend' };
}

export const getConversation = (id: string) => request<LabConversationDetail>(labEndpoints.conversation(id));

export const createConversation = (model: string) =>
  act(() => request<LabConversation>(labEndpoints.conversations, { method: 'POST', json: { model } }));

export const deleteConversation = (id: string) =>
  act(() => request<void>(labEndpoints.conversation(id), { method: 'DELETE' }));

export const clearConversation = (id: string) =>
  act(() => request<void>(labEndpoints.messages(id), { method: 'DELETE' }));

// Génération : délai illimité côté navigateur (le serveur borne déjà la durée) ; `signal` permet d'arrêter l'attente.
export const sendLabMessage = (id: string, payload: LabSendPayload, signal?: AbortSignal) =>
  act(() => request<LabMessage>(labEndpoints.messages(id), { method: 'POST', json: payload, timeoutMs: 0, signal }));

export async function listDiagnostics(): Promise<ServiceResult<LabDiagnostic[]>> {
  return { data: await request<LabDiagnostic[]>(labEndpoints.diagnostics), source: 'backend' };
}

export const testModel = (slug: string) =>
  act(() => request<LabModelTest>(labEndpoints.testModel(slug), { method: 'POST', timeoutMs: 0 }));

export const startTestAll = () =>
  act(() => request<LabTestAllStatus>(labEndpoints.testAll, { method: 'POST' }));

export const getTestAllStatus = () => request<LabTestAllStatus>(labEndpoints.testAllStatus);
