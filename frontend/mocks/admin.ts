import type {
  AdminGeneration,
  AdminModelRecord,
  AdminOverview,
  AdminTransaction,
  AdminUser,
  InfraSnapshot,
  ManagedModel,
  ModelCategory,
} from '@/types';
import { demoModels } from './models';
import { demoTransactions } from './account';
import { seeded } from './rng';

// DÉMONSTRATION : aucune de ces données ne provient d'une vraie infrastructure.

const firstNames = ['Awa', 'Koffi', 'Mariam', 'Yao', 'Fatou', 'Ibrahim', 'Sènami', 'Rodrigue', 'Aïcha', 'Daniel', 'Grâce', 'Samuel'];
const lastNames = ['Adjovi', 'Kone', 'Diallo', 'Mensah', 'Traoré', 'Agbo', 'Sow', 'Houngbo'];

function buildUsers(): AdminUser[] {
  const r = seeded(99);
  return Array.from({ length: 28 }, (_, i) => {
    const first = firstNames[i % firstNames.length];
    const last = lastNames[(i * 3) % lastNames.length];
    return {
      id: `usr_demo_${String(100 + i)}`,
      name: `${first} ${last}`,
      email: `${first}.${last}${i}@example.com`.toLowerCase(),
      createdAt: new Date(Date.UTC(2026, 6 + Math.floor(i / 5), 1 + ((i * 7) % 27))).toISOString(),
      balance: Math.round(r() * 2400),
      requests: Math.round(r() * 5200),
      status: i % 9 === 4 ? 'suspended' : 'active',
    };
  });
}

export const demoAdminUsers: AdminUser[] = buildUsers();

export const demoAdminModels: AdminModelRecord[] = demoModels.map((m) => ({
  id: m.id,
  name: m.name,
  category: m.category,
  description: m.description,
  sourceId: 'à renseigner',
  engine: 'à définir',
  enabled: false,
  deploy: 'not_deployed',
}));

export const demoManagedModels: ManagedModel[] = [
  {
    id: 'mm_demo_01',
    name: 'Exemple texte 7B',
    hfRepo: 'exemple-org/exemple-texte-7b',
    modelId: 'dark-text-01',
    license: 'À vérifier',
    category: 'text',
    weightsFormat: 'safetensors',
    engine: 'vLLM',
    download: { status: 'completed', progress: 100 },
    deploy: 'not_deployed',
  },
  {
    id: 'mm_demo_02',
    name: 'Exemple code 13B',
    hfRepo: 'exemple-org/exemple-code-13b',
    modelId: 'dark-code-01',
    license: 'À vérifier',
    category: 'code',
    weightsFormat: 'gguf',
    engine: 'llama.cpp',
    download: { status: 'downloading', progress: 42 },
    deploy: 'not_deployed',
  },
  {
    id: 'mm_demo_03',
    name: 'Exemple image XL',
    hfRepo: 'exemple-org/exemple-image-xl',
    modelId: 'dark-image-01',
    license: 'À vérifier',
    category: 'image',
    weightsFormat: 'safetensors',
    engine: 'diffusers',
    download: { status: 'none', progress: 0 },
    deploy: 'not_deployed',
  },
  {
    id: 'mm_demo_04',
    name: 'Exemple vidéo',
    hfRepo: 'exemple-org/exemple-video',
    modelId: 'dark-video-01',
    license: 'À vérifier',
    category: 'video',
    weightsFormat: 'safetensors',
    engine: 'diffusers',
    download: { status: 'failed', progress: 17 },
    deploy: 'error',
  },
];

export const demoInfrastructure: InfraSnapshot = {
  engines: [
    { id: 'eng_vllm', name: 'vLLM', status: 'online', detail: 'Démonstration' },
    { id: 'eng_llamacpp', name: 'llama.cpp', status: 'loading', detail: 'Démonstration' },
    { id: 'eng_diffusers', name: 'Diffusers', status: 'offline', detail: 'Démonstration' },
    { id: 'eng_video', name: 'Moteur vidéo', status: 'error', detail: 'Démonstration' },
  ],
  models: [
    { id: 'dark-text-01', name: 'Dark Text 01', engine: 'vLLM', status: 'online' },
    { id: 'dark-code-01', name: 'Dark Code 01', engine: 'llama.cpp', status: 'loading' },
    { id: 'dark-image-01', name: 'Dark Image 01', engine: 'Diffusers', status: 'offline' },
    { id: 'dark-video-01', name: 'Dark Video 01', engine: 'Moteur vidéo', status: 'error' },
  ],
  resources: { cpu: 38, gpu: 64, memory: 57, storage: 71 },
  queue: { pending: 6, running: 3 },
  history: Array.from({ length: 12 }, (_, i) => ({
    t: `${String(i * 2).padStart(2, '0')}h`,
    cpu: 25 + ((i * 7) % 35),
    gpu: 40 + ((i * 11) % 45),
  })),
};

const genStatuses = ['completed', 'completed', 'running', 'queued', 'failed'] as const;
const genCategories: ModelCategory[] = ['text', 'code', 'image', 'video'];

export const demoGenerations: AdminGeneration[] = Array.from({ length: 36 }, (_, i) => {
  const category = genCategories[i % 4];
  const model = demoModels.filter((m) => m.category === category)[0];
  const status = genStatuses[i % genStatuses.length];
  return {
    id: `gen_demo_${String(500 + i)}`,
    date: new Date(Date.UTC(2026, 11, 19, 20, 0, 0) - i * 47 * 60_000).toISOString(),
    user: demoAdminUsers[i % demoAdminUsers.length].email,
    model: model.id,
    category,
    status,
    durationSeconds: status === 'completed' || status === 'failed' ? 2 + ((i * 13) % 90) : null,
  };
});

export const demoAdminTransactions: AdminTransaction[] = demoTransactions.map((t, i) => ({
  ...t,
  user: demoAdminUsers[i % demoAdminUsers.length].email,
}));

export const demoAdminOverview: AdminOverview = {
  users: demoAdminUsers.length,
  activeUsers: demoAdminUsers.filter((u) => u.status === 'active').length,
  models: demoAdminModels.length,
  requests: demoAdminUsers.reduce((s, u) => s + u.requests, 0),
  revenue: 18420,
  resources: [
    { label: 'CPU', value: 38 },
    { label: 'GPU', value: 64 },
    { label: 'Mémoire', value: 57 },
    { label: 'Stockage', value: 71 },
  ],
  revenueSeries: [
    { month: 'Juil.', revenue: 1800 },
    { month: 'Août', revenue: 2400 },
    { month: 'Sept.', revenue: 2950 },
    { month: 'Oct.', revenue: 3300 },
    { month: 'Nov.', revenue: 3900 },
    { month: 'Déc.', revenue: 4070 },
  ],
  activity: [
    { id: 'act_1', date: '2026-12-19T19:10:00Z', text: 'Nouvelle inscription (démo)' },
    { id: 'act_2', date: '2026-12-19T17:42:00Z', text: 'Recharge de portefeuille (démo)' },
    { id: 'act_3', date: '2026-12-19T15:05:00Z', text: 'Compte suspendu (démo)' },
    { id: 'act_4', date: '2026-12-19T12:30:00Z', text: 'Modèle ajouté au catalogue (démo)' },
    { id: 'act_5', date: '2026-12-18T21:12:00Z', text: 'Pic de requêtes détecté (démo)' },
  ],
};
