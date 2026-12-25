// Point unique de configuration des routes API.
// Aucun composant ne doit contenir d'URL d'API en dur : tout passe par ce fichier et par services/.
// Routes alignées sur le backend (backend/app/api/routes). Celles marquées « absent du backend »
// n'existent pas encore : les services concernés affichent « fonctionnalité non disponible ».

export const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? 'http://localhost:8000';

// Tant que NEXT_PUBLIC_USE_MOCKS n'est pas explicitement "false", l'interface affiche des
// données de démonstration signalées comme telles et n'envoie aucune requête.
export const USE_MOCKS = process.env.NEXT_PUBLIC_USE_MOCKS !== 'false';

export const endpoints = {
  auth: {
    register: '/api/v1/auth/register',
    login: '/api/v1/auth/login',
    me: '/api/v1/auth/me',
    logout: '/api/v1/auth/logout',
    forgotPassword: '/api/v1/auth/forgot-password',
    resetPassword: '/api/v1/auth/reset-password',
  },
  account: {
    profile: '/api/v1/account/profile',
    password: '/api/v1/account/password',
    preferences: '/api/v1/account/preferences', // absent du backend
    delete: '/api/v1/account',
  },
  models: {
    list: '/api/v1/models',
    detail: (id: string) => `/api/v1/models/${encodeURIComponent(id)}`,
  },
  keys: {
    list: '/api/v1/keys',
    create: '/api/v1/keys',
    revoke: (id: string) => `/api/v1/keys/${encodeURIComponent(id)}`,
  },
  wallet: {
    get: '/api/v1/wallet',
    topUp: '/api/v1/wallet/top-up', // absent du backend : aucun fournisseur de paiement
  },
  transactions: '/api/v1/transactions',
  usage: '/api/v1/usage',
  recentUsage: '/api/v1/usage/recent',
  inference: {
    // Playground du dashboard : authentifié par la session (cookie), même facturation que l'API publique.
    chat: '/api/v1/playground/chat',
    // API publique (clé dak_live_…), documentée dans /docs.
    publicChat: '/v1/chat/completions',
    // Image/vidéo : tâches asynchrones, authentifiées par la session (cookie).
    images: '/api/v1/playground/images/generations',
    videos: '/api/v1/playground/videos/generations',
    imageJob: (jobId: string) => `/api/v1/playground/jobs/${encodeURIComponent(jobId)}`,
    videoJob: (jobId: string) => `/api/v1/playground/videos/${encodeURIComponent(jobId)}`,
  },
  admin: {
    users: '/api/v1/admin/users',
    userStatus: (id: string) => `/api/v1/admin/users/${encodeURIComponent(id)}/status`,
    models: '/api/v1/admin/models',
    modelDetail: (id: string) => `/api/v1/admin/models/${encodeURIComponent(id)}`,
    infrastructure: '/api/v1/admin/infrastructure/engines',
    overview: '/api/v1/admin/overview', // absent du backend
    usage: '/api/v1/admin/usage', // absent du backend
    transactions: '/api/v1/admin/transactions', // absent du backend
    pricing: '/api/v1/admin/pricing',
    hardware: '/api/v1/admin/hardware',
    recommendations: '/api/v1/admin/model-recommendations',
    storage: '/api/v1/admin/storage',
    storageCleanup: '/api/v1/admin/storage/cleanup',
    modelPricing: (id: string) => `/api/v1/admin/pricing/models/${encodeURIComponent(id)}`,
    generations: '/api/v1/admin/generations', // absent du backend
    settings: '/api/v1/admin/settings', // absent du backend
    modelManager: '/api/v1/admin/model-manager',
    modelManagerLogs: (id: string) => `/api/v1/admin/model-manager/${encodeURIComponent(id)}/logs`,
    modelManagerResources: (id: string) => `/api/v1/admin/model-manager/${encodeURIComponent(id)}/resources`,
    modelManagerAction: (id: string, action: string) =>
      `/api/v1/admin/model-manager/${encodeURIComponent(id)}/${action}`,
  },
  support: {
    contact: '/api/v1/contact', // absent du backend
  },
} as const;

// Catalogue de fiches techniques (public : lecture seule, sans cookie de session).
export const catalogEndpoints = {
  list: '/api/v1/catalog',
  detail: (slug: string) => `/api/v1/catalog/${encodeURIComponent(slug)}`,
  admin: '/api/v1/admin/catalog',
  adminSync: '/api/v1/admin/catalog/sync',
  adminSyncStatus: '/api/v1/admin/catalog/sync/status',
  adminAdd: '/api/v1/admin/catalog/entries',
  adminRegister: (slug: string) => `/api/v1/admin/catalog/${encodeURIComponent(slug)}/register`,
};

// Fournisseurs d'inférence (admin).
export const providerEndpoints = {
  list: '/api/v1/admin/providers',
  kinds: '/api/v1/admin/providers/kinds',
  one: (slug: string) => `/api/v1/admin/providers/${encodeURIComponent(slug)}`,
  test: (slug: string) => `/api/v1/admin/providers/${encodeURIComponent(slug)}/test`,
  models: (slug: string) => `/api/v1/admin/providers/${encodeURIComponent(slug)}/models`,
  model: (slug: string, model: string) =>
    `/api/v1/admin/providers/${encodeURIComponent(slug)}/models/${encodeURIComponent(model)}`,
};

// Laboratoire de test (session) et diagnostics (admin).
export const labEndpoints = {
  models: '/api/v1/lab/models',
  conversations: '/api/v1/lab/conversations',
  conversation: (id: string) => `/api/v1/lab/conversations/${encodeURIComponent(id)}`,
  messages: (id: string) => `/api/v1/lab/conversations/${encodeURIComponent(id)}/messages`,
  history: '/api/v1/lab/history',
  diagnostics: '/api/v1/admin/lab/diagnostics',
  testModel: (slug: string) => `/api/v1/admin/lab/models/${encodeURIComponent(slug)}/test`,
  testAll: '/api/v1/admin/lab/test-all',
  testAllStatus: '/api/v1/admin/lab/test-all/status',
};
