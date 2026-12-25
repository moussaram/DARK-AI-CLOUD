export type DataSource = 'demo' | 'backend';

export interface ServiceResult<T> {
  data: T;
  source: DataSource;
}

/* ---------- Modèles ---------- */
export type ModelCategory = 'text' | 'code' | 'image' | 'video';
// "available" ne doit être renvoyé que par le backend, une fois le modèle réellement déployé.
export type ModelStatus = 'available' | 'not_connected' | 'planned' | 'maintenance';

export interface AIModel {
  id: string;
  name: string;
  category: ModelCategory;
  description: string;
  capabilities: string[];
  status: ModelStatus;
  features: string[];
  useCases: string[];
  tech: { label: string; value: string }[];
  // Tarif en crédits renvoyé par le backend ; null/absent = « Tarif non configuré ».
  pricing?: ModelPricing | null;
}

export interface ModelPricing {
  unit: string; // ex. "crédits"
  inputPer1kTokens?: number;
  outputPer1kTokens?: number;
  perImage?: number;
  perVideo?: number;
}

/* ---------- Utilisateur ---------- */
export interface UserProfile {
  id: string;
  name: string;
  email: string;
  role: 'user' | 'admin';
  createdAt: string;
}

/* ---------- API Keys ---------- */
export interface ApiKey {
  id: string;
  name: string;
  prefix: string;
  // Le secret complet n'est renvoyé par le backend qu'une seule fois, à la création.
  secret?: string;
  createdAt: string;
  lastUsedAt: string | null;
  status: 'active' | 'revoked';
  isDemo?: boolean;
}

/* ---------- Portefeuille / transactions ---------- */
export type TransactionType = 'credit' | 'debit' | 'refund';
export type TransactionStatus = 'completed' | 'pending' | 'failed';

export interface Transaction {
  id: string;
  date: string;
  type: TransactionType;
  amount: number;
  status: TransactionStatus;
  detail: string;
}

export interface Wallet {
  balance: number;
  pending: number;
}

/* ---------- Usage ---------- */
export interface RecentRequest {
  id: string;
  date: string;
  model: string;
  category: ModelCategory;
  tokens: number | null;
  cost: number;
  status: 'success' | 'error';
}

export interface UsagePoint {
  date: string;
  cost: number;
  requests: number;
  tokens: number;
  images: number;
  videos: number;
}

export interface UsageData {
  series: UsagePoint[];
  summary: {
    totalCost: number;
    totalRequests: number;
    totalTokens: number;
    images: number;
    videos: number;
    modelsUsed: number;
  };
  byModel: { model: string; category: ModelCategory; requests: number }[];
  byCategory: { category: ModelCategory; value: number }[];
  monthly: { month: string; cost: number }[];
}

/* ---------- Générations ---------- */
export interface ChatMessage {
  role: 'system' | 'user' | 'assistant';
  content: string;
}

export interface ChatRequest {
  model: string;
  messages: ChatMessage[];
  temperature: number;
  max_tokens: number;
}

export interface ChatResponse {
  content: string;
}

export interface ImageRequest {
  model: string;
  prompt: string;
  size: string;
  n: number;
}

export interface ImageResponse {
  urls: string[];
}

export interface VideoRequest {
  model: string;
  prompt: string;
  duration_seconds: number;
  resolution: string;
}

export type VideoJobStatus = 'queued' | 'running' | 'completed' | 'failed';

export interface VideoJob {
  job_id: string;
  status: VideoJobStatus;
  url?: string;
  error?: string;
}

/* ---------- Administration ---------- */
export type AccountStatus = 'active' | 'suspended';

export interface AdminUser {
  id: string;
  name: string;
  email: string;
  createdAt: string;
  balance: number;
  requests: number;
  status: AccountStatus;
}

export type EngineStatus = 'online' | 'offline' | 'loading' | 'error' | 'not_integrated';

export interface InfraSnapshot {
  engines: { id: string; name: string; status: EngineStatus; detail: string }[];
  models: { id: string; name: string; engine: string; status: EngineStatus }[];
  // Mesures système : absentes tant que le backend ne les collecte pas (jamais inventées).
  resources?: { cpu: number; gpu: number; memory: number; storage: number };
  queue?: { pending: number; running: number };
  history?: { t: string; cpu: number; gpu: number }[];
}

export type GenerationStatus = 'queued' | 'running' | 'completed' | 'failed';

export interface AdminGeneration {
  id: string;
  date: string;
  user: string;
  model: string;
  category: ModelCategory;
  status: GenerationStatus;
  durationSeconds: number | null;
}

export type DownloadStatus = 'none' | 'downloading' | 'completed' | 'failed' | 'cancelled';
export type DeployStatus = 'not_deployed' | 'deploying' | 'deployed' | 'stopped' | 'error';

export interface ManagedModel {
  id: string;
  name: string;
  hfRepo: string;
  modelId: string;
  license: string;
  category: ModelCategory;
  weightsFormat: string;
  engine: string;
  download: { status: DownloadStatus; progress: number };
  deploy: DeployStatus;
  isPublic?: boolean;
  lastTest?: ModelTestResult | null;
}

export interface ModelTestResult {
  ok: boolean;
  prompt: string;
  output: string | null;
  error: string | null;
  latencyMs: number | null;
  promptTokens: number | null;
  completionTokens: number | null;
  at: string;
}

export type ManagerAction = 'verify' | 'download' | 'cancel' | 'deploy' | 'stop' | 'restart' | 'test' | 'delete';

export interface ManagerCheck {
  name: string;
  status: 'ok' | 'warning' | 'fail';
  detail: string;
}

export interface ManagerActionResult {
  model: ManagedModel | null;
  checks?: ManagerCheck[] | null;
  jobId?: string | null;
  message: string;
}

export interface ModelLogs {
  events: { at: string; action: string; details: Record<string, unknown> }[];
  downloads: { status: string; progress: number; error: string | null; startedAt: string; finishedAt: string | null }[];
}

export interface ModelResources {
  loadedModels: { name: string; sizeBytes: number | null; sizeVramBytes: number | null; expiresAt: string | null }[] | null;
  engineNote: string | null;
  backendHost: { ramTotalGb: number | null; ramAvailableGb: number | null; cpuCores: number | null; gpus: string[]; declared: boolean };
  hostNote: string;
}

export interface AdminModelRecord {
  id: string;
  name: string;
  category: ModelCategory;
  description: string;
  sourceId: string;
  engine: string;
  enabled: boolean;
  deploy: DeployStatus;
}

export interface AdminOverview {
  users: number;
  activeUsers: number;
  models: number;
  requests: number;
  revenue: number;
  resources: { label: string; value: number }[];
  revenueSeries: { month: string; revenue: number }[];
  activity: { id: string; date: string; text: string }[];
}

export interface AdminTransaction extends Transaction {
  user: string;
}

export interface PricingEntry {
  modelId: string;
  modelName: string;
  category: ModelCategory;
  pricing: ModelPricing | null;
}

/* ---------- Ressources matérielles (admin) ---------- */

export interface HardwareInfo {
  ramTotalGb: number | null;
  ramAvailableGb: number | null;
  cpuCores: number | null;
  gpus: { name: string; vramTotalGb: number; vramFreeGb: number }[];
  declared: boolean;
  diskTotalGb: number;
  diskFreeGb: number;
  notes: string[];
}

export interface ModelRecommendation {
  slug: string;
  name: string;
  engine: string;
  sourceRepo: string;
  diskGb: number;
  license: string;
  commercialUse: 'yes' | 'no' | 'unknown';
  note: string;
  recommended: boolean;
  fit: {
    verdict: 'ok' | 'tight' | 'too_heavy';
    mode: 'gpu' | 'cpu' | null;
    reasons: string[];
    suggestions: string[];
    ramNeededGb: number | null;
  };
}

export interface Recommendations {
  hardware: HardwareInfo;
  options: ModelRecommendation[];
  message: string;
  licenseNotice: string;
}

export interface StorageReport {
  diskTotalGb: number;
  diskFreeGb: number;
  modelsGb: number;
  mediaGb: number;
  tempFiles: number;
  tempGb: number;
  expiredMediaJobs: number;
  models: { slug: string; status: string | null; sizeGb: number; removableHint: string }[];
}

export interface CleanupResult {
  freedGb: number;
  tempFilesRemoved: number;
  mediaJobsPurged: number;
  orphansRemoved: number;
}

/* ---------- Catalogue : une fiche par version de modèle (données Hugging Face) ---------- */
// Toute valeur absente est null : l'interface affiche « Information non documentée ».
export interface CatalogDatasheet {
  officialName?: string | null;
  organization?: string | null;
  repo?: string | null;
  repoUrl?: string | null;
  releasedAt?: string | null;
  releasedNote?: string | null;
  lastModified?: string | null;
  gated?: boolean;
  pipelineTag?: string | null;
  libraryName?: string | null;
  tags?: string[] | null;
  declaredTasks?: string[] | null;
  pipelineClasses?: string[] | null;
  description?: string | null;
  descriptionNote?: string | null;
  architecture?: string | null;
  modelType?: string | null;
  architectureDetails?: Record<string, number> | null;
  parametersBillion?: number | null;
  precisions?: string[] | null;
  contextLength?: number | null;
  weightsSizeGb?: number | null;
  weightsFileCount?: number | null;
  weightsFormats?: string[] | null;
  repoStorageGb?: number | null;
  engines?: string[] | null;
  enginesNote?: string | null;
  license?: { spdx: string | null; name: string | null; url: string | null; commercialUse: 'yes' | 'no' | 'unknown' };
  requirements?: {
    ramMinGb: number | null;
    ramRecommendedGb: number | null;
    cpu: string | null;
    gpu: string | null;
    vramMinGb: number | null;
    vramRecommendedGb: number | null;
    diskGb: number | null;
    lowerBoundMemoryGb: number | null;
  };
  sourceUrl?: string | null;
  // Citations littérales de la model card / de la licence : jamais interprétées.
  card?: {
    hardwareExcerpts: string[] | null;
    useCaseExcerpts: string[] | null;
    mediaExcerpts: string[] | null;
    mentionedResolutions: string[] | null;
    mentionedFps: string[] | null;
    mentionedFrames: string[] | null;
    mentionedDurations: string[] | null;
    mentionedEngines: string[] | null;
    mentionedQuantizations: string[] | null;
  };
  licenseExcerpts?: string[] | null;
  baseModel?: string | null;
  officialQuantizedRepos?: string[] | null;
}

export interface CatalogEntry {
  id: string;
  slug: string;
  category: ModelCategory;
  family: string;
  name: string;
  repo: string;
  datasheet: CatalogDatasheet;
  installationStatus: string;
  deploymentStatus: string;
  registryModelId: string | null;
  pricing: ModelPricing | null;
  // Champs réservés à l'administrateur
  syncStatus?: 'pending' | 'synced' | 'not_found' | 'error';
  syncError?: string | null;
  syncedAt?: string | null;
}

// ---------- Fournisseurs d'inférence (admin) ----------
export interface ProviderKind {
  key: string;
  name: string;
  routable: boolean;
  categories: string[];
  streaming: boolean;
  freeLimits: string;
  notes: string;
}

export interface ProviderHardware {
  hardwareType: string | null;
  gpu: string | null;
  vramGb: number | null;
  ramGb: number | null;
  timeLimitS: number | null;
}

export interface InferenceProvider {
  slug: string;
  name: string;
  kind: string;
  kindName: string;
  routable: boolean;
  baseUrl: string | null;
  secretEnv: string | null;
  secretConfigured: boolean | null;
  config: Record<string, unknown>;
  hardware: ProviderHardware;
  resources: Record<string, unknown>;
  quotaRemaining: null;
  freeLimits: string;
  streaming: boolean;
  enabled: boolean;
  status: 'unknown' | 'online' | 'offline' | 'error' | 'quota_exhausted' | 'manual';
  lastCheckedAt: string | null;
  lastError: string | null;
  errors: { at: string; message: string }[];
  suspendedUntil: string | null;
  models: { modelSlug: string; remoteName: string | null; priority: number }[];
}

export interface ProviderCreatePayload {
  slug: string;
  name: string;
  kind: string;
  baseUrl?: string;
  secretEnv?: string;
  config?: Record<string, unknown>;
  hardware?: Record<string, unknown>;
}

export interface ProviderTestResult {
  status: string;
  detail: string;
  provider: InferenceProvider;
}

// ---------- Laboratoire (données toujours issues du backend, jamais de démonstration) ----------
export interface LabTask {
  key: string;
  label: string;
  needsLanguage: boolean;
}

export interface LabModel {
  id: string;
  name: string;
  category: ModelCategory;
  description: string;
  capabilities: string[];
  status: string;
  usable: boolean;
  unavailableReason: string | null;
  provider: { slug: string | null; name: string; kind: string } | null;
  tasks: LabTask[];
  pricing: ModelPricing | null;
  lastTestOk: boolean | null;
  lastTestAt: string | null;
}

export interface LabConversation {
  id: string;
  title: string;
  model: string;
  createdAt: string;
  updatedAt: string;
}

export interface LabMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  task: string;
  model: string | null;
  provider: string | null;
  status: 'ok' | 'error';
  durationMs: number | null;
  promptTokens: number | null;
  completionTokens: number | null;
  usageEstimated: boolean;
  costMicro: number | null;
  errorCode: string | null;
  errorMessage: string | null;
  createdAt: string;
}

export interface LabConversationDetail extends LabConversation {
  messages: LabMessage[];
}

export interface LabSendPayload {
  content: string;
  model?: string;
  task: string;
  language?: string;
  temperature: number;
  maxTokens?: number;
}

export interface LabModelTest {
  model: string;
  category: string;
  provider: string | null;
  task: string;
  ok: boolean;
  durationMs: number | null;
  promptTokens: number | null;
  completionTokens: number | null;
  outputExcerpt: string | null;
  errorCode: string | null;
  errorMessage: string | null;
  createdAt: string;
}

export interface LabDiagnostic {
  model: string;
  name: string;
  category: string;
  status: string;
  providers: string[];
  functional: boolean;
  misconfigured: boolean;
  issues: string[];
  lastTest: LabModelTest | null;
}

export interface LabTestAllStatus {
  running: boolean;
  done: number;
  total: number;
}
