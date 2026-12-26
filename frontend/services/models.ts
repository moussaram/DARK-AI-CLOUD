import { USE_MOCKS, endpoints } from '@/config/api';
import { modelPricing } from '@/config/pricing';
import { demoModels } from '@/mocks/models';
import type { AIModel, ModelPricing, ServiceResult } from '@/types';
import { ensureAwake, read, request } from './api';

export function listModels(): Promise<ServiceResult<AIModel[]>> {
  return read(
    () => request<AIModel[]>(endpoints.models.list),
    () => demoModels,
  );
}

export async function getModel(id: string): Promise<ServiceResult<AIModel | null>> {
  return read(
    () => request<AIModel | null>(endpoints.models.detail(id)),
    () => demoModels.find((m) => m.id === id) ?? null,
  );
}

// Tarif : fourni par le backend avec chaque modèle (null = « Tarif non configuré »).
// config/pricing.ts n'est consulté qu'en mode démonstration.
export function getModelPricing(model: AIModel): ModelPricing | null {
  if (model.pricing !== undefined) return model.pricing; // fourni par le backend (null = tarif non configuré)
  return USE_MOCKS ? (modelPricing[model.id] ?? null) : null; // config/pricing.ts : démonstration uniquement
}

// Pages publiques : TOUJOURS le registre réel du backend, même si l'interface est en mode démonstration
// (afficher des modèles fictifs aux visiteurs serait trompeur). Réveille d'abord l'API gratuite si elle dormait.
export async function listModelsLive(): Promise<ServiceResult<AIModel[]>> {
  await ensureAwake();
  return { data: await request<AIModel[]>(endpoints.models.list, { timeoutMs: 60_000 }), source: 'backend' };
}

export async function getModelLive(id: string): Promise<ServiceResult<AIModel | null>> {
  await ensureAwake();
  return { data: await request<AIModel | null>(endpoints.models.detail(id), { timeoutMs: 60_000 }), source: 'backend' };
}
