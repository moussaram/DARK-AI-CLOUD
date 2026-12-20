// Point unique de configuration des routes API.
// Aucun composant ne doit contenir d'URL d'API en dur : tout passe par ce fichier et par services/.
// Les routes ci-dessous sont des contrats PRÉVISIONNELS, à valider lors du développement du backend.

export const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? 'http://localhost:8000';

// Tant que NEXT_PUBLIC_USE_MOCKS n'est pas explicitement "false", l'interface affiche des
// données de démonstration signalées comme telles et n'envoie aucune requête.
export const USE_MOCKS = process.env.NEXT_PUBLIC_USE_MOCKS !== 'false';

export const endpoints = {
  auth: {
    register: '/api/v1/auth/register',
    login: '/api/v1/auth/login',
    me: '/api/v1/auth/me',
    forgotPassword: '/api/v1/auth/forgot-password', // proposé
    resetPassword: '/api/v1/auth/reset-password', // proposé
  },
  account: {
    profile: '/api/v1/account/profile', // proposé
    password: '/api/v1/account/password', // proposé
    preferences: '/api/v1/account/preferences', // proposé
    delete: '/api/v1/account', // proposé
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
    topUp: '/api/v1/wallet/top-up', // proposé
  },
  transactions: '/api/v1/transactions',
  usage: '/api/v1/usage',
  inference: {
    chat: '/v1/chat/completions',
    images: '/v1/images/generations',
    videos: '/v1/videos/generations',
    videoJob: (jobId: string) => `/v1/videos/${encodeURIComponent(jobId)}`,
  },
  admin: {
    users: '/api/v1/admin/users',
    userStatus: (id: string) => `/api/v1/admin/users/${encodeURIComponent(id)}/status`, // proposé
    models: '/api/v1/admin/models',
    modelDetail: (id: string) => `/api/v1/admin/models/${encodeURIComponent(id)}`, // proposé
    infrastructure: '/api/v1/admin/infrastructure',
    overview: '/api/v1/admin/overview', // proposé
    usage: '/api/v1/admin/usage', // proposé
    transactions: '/api/v1/admin/transactions', // proposé
    pricing: '/api/v1/admin/pricing', // proposé
    generations: '/api/v1/admin/generations', // proposé
    settings: '/api/v1/admin/settings', // proposé
    modelManager: '/api/v1/admin/model-manager', // proposé
    modelManagerAction: (id: string, action: string) =>
      `/api/v1/admin/model-manager/${encodeURIComponent(id)}/${action}`, // proposé
  },
  support: {
    contact: '/api/v1/contact', // proposé
  },
} as const;
