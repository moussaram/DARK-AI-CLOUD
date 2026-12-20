import { API_BASE_URL, USE_MOCKS } from '@/config/api';
import type { ServiceResult } from '@/types';

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

// Levée par toute action (création, paiement, génération…) tant que le backend n'est pas connecté.
export class BackendNotConnectedError extends Error {
  constructor(message = "Le backend n'est pas encore connecté : aucune action n'a été effectuée.") {
    super(message);
    this.name = 'BackendNotConnectedError';
  }
}

interface RequestOptions extends Omit<RequestInit, 'body'> {
  json?: unknown;
  formData?: FormData;
}

export async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { json, formData, headers, ...rest } = options;
  const finalHeaders = new Headers(headers);
  let body: BodyInit | undefined;
  if (formData) {
    body = formData;
  } else if (json !== undefined) {
    finalHeaders.set('Content-Type', 'application/json');
    body = JSON.stringify(json);
  }
  finalHeaders.set('Accept', 'application/json');

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...rest,
      headers: finalHeaders,
      body,
      credentials: 'include', // session gérée côté backend (cookie HttpOnly)
    });
  } catch {
    throw new ApiError('Impossible de joindre le serveur.', 0);
  }

  if (!response.ok) {
    let message = `Erreur ${response.status}`;
    try {
      const payload = (await response.json()) as { detail?: string; message?: string };
      message = payload.detail ?? payload.message ?? message;
    } catch {
      /* corps non JSON */
    }
    throw new ApiError(message, response.status);
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

const delay = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

// Lecture : données de démonstration en mode mock, sinon appel réel (sans repli silencieux).
export async function read<T>(live: () => Promise<T>, demo: () => T): Promise<ServiceResult<T>> {
  if (USE_MOCKS) {
    await delay(350);
    return { data: demo(), source: 'demo' };
  }
  return { data: await live(), source: 'backend' };
}

// Action : refusée en mode mock, jamais simulée comme un succès.
export async function act<T>(live: () => Promise<T>): Promise<T> {
  if (USE_MOCKS) throw new BackendNotConnectedError();
  return live();
}

export function errorMessage(error: unknown): string {
  if (error instanceof Error) return error.message;
  return 'Une erreur inattendue est survenue.';
}
