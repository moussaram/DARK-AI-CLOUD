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
  ManagerActionResult,
  ModelLogs,
  ModelResources,
  ManagerAction,
  CleanupResult,
  DeployStatus,
  EngineStatus,
  ModelCategory,
  ModelPricing,
  Recommendations,
  StorageReport,
  PricingEntry,
  ServiceResult,
} from '@/types';
import { act, read, request, unavailable } from './api';

// L'accès à ces routes doit être contrôlé par le backend (rôle administrateur).
// Le frontend n'effectue aucune vérification de sécurité.

const NO_ROUTE = (feature: string) =>
  `${feature} : fonctionnalité non disponible, la route correspondante n'existe pas encore dans le backend.`;

export const getAdminOverview = (): Promise<ServiceResult<AdminOverview>> =>
  read(
    () => unavailable(NO_ROUTE("Vue d'ensemble")),
    () => demoAdminOverview,
  );

export const listAdminUsers = (): Promise<ServiceResult<AdminUser[]>> =>
  read(() => request<AdminUser[]>(endpoints.admin.users), () => demoAdminUsers);

export const setUserStatus = (id: string, status: AccountStatus) =>
  act(() => request<void>(endpoints.admin.userStatus(id), { method: 'PATCH', json: { status } }));

/* ---------- Modèles (registre) ---------- */

interface BackendAdminModel {
  id: string;
  name: string;
  description: string;
  category: ModelCategory;
  engine: string;
  status: string;
  isPublic: boolean;
  sourceRepo: string | null;
}

// Le statut du registre (available, installed, failed…) est traduit pour l'affichage ; seul
// « available » signifie réellement opérationnel (décidé par le backend après test).
const deployFromStatus = (status: string): DeployStatus =>
  status === 'available'
    ? 'deployed'
    : status === 'deploying'
      ? 'deploying'
      : status === 'stopped'
        ? 'stopped'
        : status === 'failed'
          ? 'error'
          : 'not_deployed';

export const listAdminModels = (): Promise<ServiceResult<AdminModelRecord[]>> =>
  read(
    async () => {
      const rows = await request<BackendAdminModel[]>(endpoints.admin.models);
      return rows.map(
        (m): AdminModelRecord => ({
          id: m.id,
          name: m.name,
          category: m.category,
          description: m.description,
          sourceId: m.sourceRepo ?? '',
          engine: m.engine,
          enabled: m.isPublic,
          deploy: deployFromStatus(m.status),
        }),
      );
    },
    () => demoAdminModels,
  );

const toPricingPayload = (pricing: ModelPricing) => ({
  inputPer1kTokens: pricing.inputPer1kTokens ?? null,
  outputPer1kTokens: pricing.outputPer1kTokens ?? null,
  perImage: pricing.perImage ?? null,
  perVideo: pricing.perVideo ?? null,
});

// Création : le moteur « ollama » vient d'Ollama, les autres d'un dépôt Hugging Face. La licence
// reste « inconnue » tant qu'elle n'est pas renseignée : le backend refuse alors la publication.
export const saveAdminModel = (
  model: Partial<AdminModelRecord> & { id: string; pricing?: ModelPricing },
) =>
  act(async () => {
    const exists = (await request<BackendAdminModel[]>(endpoints.admin.models)).some(
      (m) => m.id === model.id,
    );
    if (!exists) {
      await request<void>(endpoints.admin.models, {
        method: 'POST',
        json: {
          slug: model.id,
          name: model.name,
          description: model.description ?? '',
          category: model.category,
          engine: model.engine,
          sourceProvider: model.engine === 'ollama' ? 'ollama' : 'huggingface',
          sourceRepo: model.sourceId,
        },
      });
    } else {
      await request<void>(endpoints.admin.modelDetail(model.id), {
        method: 'PATCH',
        json: {
          ...(model.name !== undefined && { name: model.name }),
          ...(model.description !== undefined && { description: model.description }),
          ...(model.sourceId !== undefined && { sourceRepo: model.sourceId }),
          ...(model.enabled !== undefined && { isPublic: model.enabled }),
        },
      });
    }
    if (model.pricing) {
      await request<void>(endpoints.admin.modelPricing(model.id), {
        method: 'PUT',
        json: toPricingPayload(model.pricing),
      });
    }
  });

export const removeAdminModel = (id: string) =>
  act(() => request<void>(endpoints.admin.modelDetail(id), { method: 'DELETE' }));

/* ---------- Infrastructure ---------- */

interface BackendEngine {
  key: string;
  name: string;
  integrated: boolean;
  status: string;
  detail: string;
}

const engineStatus = (status: string): EngineStatus =>
  status === 'online'
    ? 'online'
    : status === 'offline'
      ? 'offline'
      : status === 'not_integrated'
        ? 'not_integrated'
        : 'error';

// Seuls les états réellement mesurés par le backend sont affichés : pas de CPU/GPU/file d'attente
// tant que le backend ne les collecte pas.
export const getInfrastructure = (): Promise<ServiceResult<InfraSnapshot>> =>
  read(
    async () => {
      const [engines, models] = await Promise.all([
        request<BackendEngine[]>(endpoints.admin.infrastructure),
        request<BackendAdminModel[]>(endpoints.admin.models),
      ]);
      return {
        engines: engines.map((e) => ({
          id: e.key,
          name: e.name,
          status: engineStatus(e.status),
          detail: e.detail,
        })),
        models: models.map((m) => ({
          id: m.id,
          name: m.name,
          engine: m.engine,
          status: (m.status === 'available' ? 'online' : m.status === 'failed' ? 'error' : 'offline') as EngineStatus,
        })),
      };
    },
    () => demoInfrastructure,
  );

export const listAdminTransactions = (): Promise<ServiceResult<AdminTransaction[]>> =>
  read(
    () => unavailable(NO_ROUTE('Transactions')),
    () => demoAdminTransactions,
  );

export const listGenerations = (): Promise<ServiceResult<AdminGeneration[]>> =>
  read(
    () => unavailable(NO_ROUTE('Générations')),
    () => demoGenerations,
  );

/* ---------- Model Manager ---------- */

export const listManagedModels = (): Promise<ServiceResult<ManagedModel[]>> =>
  read(() => request<ManagedModel[]>(endpoints.admin.modelManager), () => demoManagedModels);

// Aucun téléchargement ni déploiement n'est lancé depuis le navigateur : le frontend ne fait
// que demander une action prédéfinie au backend, qui est seul responsable de l'exécuter.
export const runManagerAction = (id: string, action: ManagerAction) =>
  act(() => request<ManagerActionResult>(endpoints.admin.modelManagerAction(id, action), { method: 'POST', timeoutMs: 0 }));

export const getModelLogs = (id: string) => act(() => request<ModelLogs>(endpoints.admin.modelManagerLogs(id)));
export const getModelResources = (id: string) => act(() => request<ModelResources>(endpoints.admin.modelManagerResources(id)));

// Publier / retirer du catalogue public : le backend refuse si la licence ne confirme pas l'usage commercial.
export const setModelPublished = (id: string, isPublic: boolean) =>
  act(() => request<void>(`${endpoints.admin.models}/${encodeURIComponent(id)}`, { method: 'PATCH', json: { isPublic } }));

// Enregistrement dans le registre (statut « registered ») : rien n'est téléchargé.
export const registerManagedModel = (payload: Omit<ManagedModel, 'id' | 'download' | 'deploy'>) =>
  act(() =>
    request<void>(endpoints.admin.models, {
      method: 'POST',
      json: {
        slug: payload.modelId,
        name: payload.name,
        description: '',
        category: payload.category,
        engine: payload.engine,
        sourceProvider: payload.engine === 'ollama' ? 'ollama' : 'huggingface',
        sourceRepo: payload.hfRepo,
        licenseName: payload.license,
      },
    }),
  );

/* ---------- Tarification ---------- */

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

export const savePlatformSettings = (payload: Record<string, string | boolean | number>) => {
  void payload;
  return act(async () => unavailable(NO_ROUTE('Paramètres de la plateforme')));
};

export const savePricing = (payload: unknown) =>
  act(async () => {
    const { models } = payload as { models?: Record<string, ModelPricing | undefined> };
    for (const [slug, pricing] of Object.entries(models ?? {})) {
      if (!pricing) continue;
      await request<void>(endpoints.admin.modelPricing(slug), {
        method: 'PUT',
        json: toPricingPayload(pricing),
      });
    }
  });

/* ---------- Ressources matérielles et stockage (mode réel uniquement) ---------- */

export const getRecommendations = () => request<Recommendations>(endpoints.admin.recommendations);
export const getStorageReport = () => request<StorageReport>(endpoints.admin.storage);
export const cleanupStorage = (removeOrphans: boolean) =>
  act(() => request<CleanupResult>(endpoints.admin.storageCleanup, { method: 'POST', json: { removeOrphans } }));
