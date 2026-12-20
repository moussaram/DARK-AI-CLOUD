import type { ApiKey, RecentRequest, Transaction, UserProfile, Wallet } from '@/types';
import { seeded } from './rng';

// DÉMONSTRATION : toutes les données de ce fichier sont fictives.

export const demoUser: UserProfile = {
  id: 'usr_demo_0001',
  name: 'Utilisateur démo',
  email: 'demo@example.com',
  role: 'user',
  createdAt: '2026-09-14T09:30:00Z',
};

export const demoWallet: Wallet = { balance: 1250, pending: 200 };

export const demoKeys: ApiKey[] = [
  {
    id: 'key_demo_01',
    name: 'Application web (démo)',
    prefix: 'dak_demo_a1b2',
    secret: 'dak_demo_a1b2c3d4e5f6a7b8c9d0e1f2',
    createdAt: '2026-10-02T10:12:00Z',
    lastUsedAt: '2026-12-19T16:42:00Z',
    status: 'active',
    isDemo: true,
  },
  {
    id: 'key_demo_02',
    name: 'Scripts internes (démo)',
    prefix: 'dak_demo_c3d4',
    secret: 'dak_demo_c3d4e5f6a7b8c9d0e1f2a3b4',
    createdAt: '2026-11-05T14:03:00Z',
    lastUsedAt: '2026-12-11T08:15:00Z',
    status: 'active',
    isDemo: true,
  },
  {
    id: 'key_demo_03',
    name: 'Ancien prototype (démo)',
    prefix: 'dak_demo_e5f6',
    secret: 'dak_demo_e5f6a7b8c9d0e1f2a3b4c5d6',
    createdAt: '2026-09-20T18:40:00Z',
    lastUsedAt: null,
    status: 'revoked',
    isDemo: true,
  },
];

const details = [
  'Recharge de crédits',
  'Requête dark-text-01',
  'Requête dark-code-01',
  'Image dark-image-01',
  'Vidéo dark-video-01',
  'Remboursement de requête échouée',
];

function buildTransactions(): Transaction[] {
  const r = seeded(7);
  const out: Transaction[] = [];
  const end = Date.UTC(2026, 11, 19, 18, 0, 0);
  for (let i = 0; i < 42; i++) {
    const kind = r();
    const type = kind < 0.18 ? 'credit' : kind < 0.26 ? 'refund' : 'debit';
    const amount =
      type === 'credit' ? 200 + Math.round(r() * 8) * 100 : Math.round((2 + r() * 38) * 100) / 100;
    const statusRoll = r();
    const status = statusRoll < 0.06 ? 'failed' : statusRoll < 0.12 ? 'pending' : 'completed';
    const detail =
      type === 'credit'
        ? details[0]
        : type === 'refund'
          ? details[5]
          : details[1 + Math.floor(r() * 4)];
    out.push({
      id: `txn_demo_${String(1000 + i)}`,
      date: new Date(end - i * 1000 * 60 * 60 * (9 + Math.floor(r() * 20))).toISOString(),
      type,
      amount,
      status,
      detail,
    });
  }
  return out;
}

export const demoTransactions: Transaction[] = buildTransactions();

export const demoRecentRequests: RecentRequest[] = [
  { id: 'req_demo_01', date: '2026-12-19T16:42:00Z', model: 'dark-text-01', category: 'text', tokens: 1420, cost: 1.2, status: 'success' },
  { id: 'req_demo_02', date: '2026-12-19T15:10:00Z', model: 'dark-code-01', category: 'code', tokens: 2310, cost: 2.4, status: 'success' },
  { id: 'req_demo_03', date: '2026-12-19T13:55:00Z', model: 'dark-image-01', category: 'image', tokens: null, cost: 8, status: 'success' },
  { id: 'req_demo_04', date: '2026-12-19T11:20:00Z', model: 'dark-text-01', category: 'text', tokens: 640, cost: 0.6, status: 'error' },
  { id: 'req_demo_05', date: '2026-12-18T20:05:00Z', model: 'dark-video-01', category: 'video', tokens: null, cost: 35, status: 'success' },
  { id: 'req_demo_06', date: '2026-12-18T17:48:00Z', model: 'dark-code-01', category: 'code', tokens: 1890, cost: 1.9, status: 'success' },
  { id: 'req_demo_07', date: '2026-12-18T09:31:00Z', model: 'dark-text-01', category: 'text', tokens: 980, cost: 0.9, status: 'success' },
  { id: 'req_demo_08', date: '2026-12-17T22:14:00Z', model: 'dark-image-01', category: 'image', tokens: null, cost: 8, status: 'success' },
];
