import { USE_MOCKS, endpoints } from '@/config/api';
import { demoKeys } from '@/mocks/account';
import type { ApiKey, ServiceResult } from '@/types';
import { read, request } from './api';

export function listKeys(): Promise<ServiceResult<ApiKey[]>> {
  return read(
    () => request<ApiKey[]>(endpoints.keys.list),
    () => demoKeys,
  );
}

function randomHex(length: number): string {
  const bytes = new Uint8Array(Math.ceil(length / 2));
  crypto.getRandomValues(bytes);
  return Array.from(bytes, (b) => b.toString(16).padStart(2, '0'))
    .join('')
    .slice(0, length);
}

// En mode démo, la clé créée est un simple objet visuel, préfixé "dak_demo_" et signalé comme
// non valide. Elle n'ouvre aucun accès. En mode backend, le secret n'est affiché qu'à la création.
export async function createKey(name: string): Promise<ServiceResult<ApiKey>> {
  if (USE_MOCKS) {
    const secret = `dak_demo_${randomHex(24)}`;
    return {
      source: 'demo',
      data: {
        id: `key_demo_${randomHex(6)}`,
        name,
        prefix: secret.slice(0, 13),
        secret,
        createdAt: new Date().toISOString(),
        lastUsedAt: null,
        status: 'active',
        isDemo: true,
      },
    };
  }
  const data = await request<ApiKey>(endpoints.keys.create, { method: 'POST', json: { name } });
  return { data, source: 'backend' };
}

export async function revokeKey(id: string): Promise<ServiceResult<null>> {
  if (USE_MOCKS) return { data: null, source: 'demo' };
  await request<void>(endpoints.keys.revoke(id), { method: 'DELETE' });
  return { data: null, source: 'backend' };
}
