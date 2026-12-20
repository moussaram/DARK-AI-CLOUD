import { endpoints } from '@/config/api';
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

// Tarifs : configuration frontend temporaire (config/pricing.ts), à remplacer par le backend.
export function getModelPricing(modelId: string): ModelPricing | null {
  return modelPricing[modelId] ?? null;
}
