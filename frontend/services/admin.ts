import { endpoints } from '@/config/api';
import { modelPricing } from '@/config/pricing';
import {
  demoAdminModels,
  demoAdminOverview,
  demoAdminTransactions,
  demoAdminUsers,
  demoGenerations,
  demoInfrastructure,
  demoManagedModels,
} from '@/mocks/admin';
import { demoModels } from '@/mocks/models';
import type {
  AccountStatus,
  AdminGeneration,
  AdminModelRecord,
  AdminOverview,
  AdminTransaction,
  AdminUser,
  InfraSnapshot,
  ManagedModel,
  ManagerAction,
  ModelPricing,
  PricingEntry,
  ServiceResult,
} from '@/types';
import { act, read, request } from './api';

// L'accès à ces routes doit être contrôlé par le backend (rôle administrateur).
// Le frontend n'effectue aucune vérification de sécurité.

export const getAdminOverview = (): Promise<ServiceResult<AdminOverview>> =>
  read(() => request<AdminOverview>(endpoints.admin.overview), () => demoAdminOverview);

export const listAdminUsers = (): Promise<ServiceResult<AdminUser[]>> =>
  read(() => request<AdminUser[]>(endpoints.admin.users), () => demoAdminUsers);

export const setUserStatus = (id: string, status: AccountStatus) =>
  act(() => request<void>(endpoints.admin.userStatus(id), { method: 'PUT', json: { status } }));

export const listAdminModels = (): Promise<ServiceResult<AdminModelRecord[]>> =>
  read(() => request<AdminModelRecord[]>(endpoints.admin.models), () => demoAdminModels);

export const saveAdminModel = (
  model: Partial<AdminModelRecord> & { id: string; pricing?: ModelPricing },
) =>
  act(() =>
    request<void>(endpoints.admin.modelDetail(model.id), { method: 'PUT', json: model }),
  );

export const removeAdminModel = (id: string) =>
  act(() => request<void>(endpoints.admin.modelDetail(id), { method: 'DELETE' }));

export const getInfrastructure = (): Promise<ServiceResult<InfraSnapshot>> =>
  read(() => request<InfraSnapshot>(endpoints.admin.infrastructure), () => demoInfrastructure);

export const listAdminTransactions = (): Promise<ServiceResult<AdminTransaction[]>> =>
  read(
    () => request<AdminTransaction[]>(endpoints.admin.transactions),
    () => demoAdminTransactions,
  );

export const listGenerations = (): Promise<ServiceResult<AdminGeneration[]>> =>
  read(() => request<AdminGeneration[]>(endpoints.admin.generations), () => demoGenerations);

export const listManagedModels = (): Promise<ServiceResult<ManagedModel[]>> =>
  read(() => request<ManagedModel[]>(endpoints.admin.modelManager), () => demoManagedModels);

// Aucun téléchargement ni déploiement n'est lancé depuis le navigateur : le frontend ne fait
// que demander l'action au backend, qui est seul responsable de l'exécuter.
export const runManagerAction = (id: string, action: ManagerAction) =>
  act(() =>
    request<void>(endpoints.admin.modelManagerAction(id, action), {
      method: action === 'delete' ? 'DELETE' : 'POST',
    }),
  );

export const registerManagedModel = (payload: Omit<ManagedModel, 'id' | 'download' | 'deploy'>) =>
  act(() => request<ManagedModel>(endpoints.admin.modelManager, { method: 'POST', json: payload }));

export const listPricingEntries = (): Promise<ServiceResult<PricingEntry[]>> =>
  read(
    () => request<PricingEntry[]>(endpoints.admin.pricing),
    () =>
      demoModels.map((m) => ({
        modelId: m.id,
        modelName: m.name,
        category: m.category,
        pricing: modelPricing[m.id] ?? null,
      })),
  );

export const savePlatformSettings = (payload: Record<string, string | boolean | number>) =>
  act(() => request<void>(endpoints.admin.settings, { method: 'PUT', json: payload }));

export const savePricing = (payload: unknown) =>
  act(() => request<void>(endpoints.admin.pricing, { method: 'PUT', json: payload }));
