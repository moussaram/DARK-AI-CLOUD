import { USE_MOCKS, endpoints } from '@/config/api';
import { modelPricing } from '@/config/pricing';
import { demoModels } from '@/mocks/models';
import type { AIModel, ModelPricing, ServiceResult } from '@/types';
import { read, request } from './api';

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
  if (USE_MOCKS) return modelPricing[model.id] ?? null;
  return model.pricing ?? null;
}
