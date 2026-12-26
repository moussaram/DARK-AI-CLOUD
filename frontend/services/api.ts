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

// Levée quand une fonctionnalité de l'interface n'a pas (encore) de route côté backend.
export class FeatureUnavailableError extends Error {
  constructor(message: string) {
    super(message);
    this.name = 'FeatureUnavailableError';
  }
}

export function unavailable(message: string): never {
  throw new FeatureUnavailableError(message);
}

// Levée par toute action (création, paiement, génération…) tant que le backend n'est pas connecté.
export class RequestAbortedError extends Error {
  constructor() {
    super('Attente interrompue. Le serveur peut terminer la génération et la facturer.');
    this.name = 'RequestAbortedError';
  }
}

export class BackendNotConnectedError extends Error {
  constructor(message = "Le backend n'est pas encore connecté : aucune action n'a été effectuée.") {
    super(message);
    this.name = 'BackendNotConnectedError';
  }
}

interface RequestOptions extends Omit<RequestInit, 'body'> {
  timeoutMs?: number; // 0 = sans limite
  json?: unknown;
  formData?: FormData;
}

export async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { json, formData, headers, timeoutMs: timeoutOption, signal: externalSignal, ...rest } = options;
  // Délai maximum pour les lectures uniquement (les générations peuvent durer longtemps).
  const timeoutMs = timeoutOption ?? ((rest.method ?? 'GET').toUpperCase() === 'GET' ? 45_000 : 0);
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
  const controller = new AbortController();
  if (externalSignal) {
    if (externalSignal.aborted) controller.abort();
    else externalSignal.addEventListener('abort', () => controller.abort(), { once: true });
  }
  const timer = timeoutMs > 0 ? setTimeout(() => controller.abort(), timeoutMs) : null;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...rest,
      headers: finalHeaders,
      body,
      credentials: 'include', // session gérée côté backend (cookie HttpOnly)
      signal: controller.signal,
    });
  } catch {
    if (externalSignal?.aborted) throw new RequestAbortedError();
    throw new ApiError(
      controller.signal.aborted
        ? "Le serveur met trop de temps à répondre (il peut être en cours de démarrage sur l'offre gratuite)."
        : 'Impossible de joindre le serveur (réseau ou autorisation CORS).',
      0,
    );
  } finally {
    if (timer) clearTimeout(timer);
  }

  if (!response.ok) {
    let message = `Erreur ${response.status}`;
    try {
      // Format du backend : { error: { message, type, code, request_id } } (compatible OpenAI).
      const payload = (await response.json()) as {
        error?: { message?: string };
        detail?: unknown;
        message?: string;
      };
      const detail = typeof payload.detail === 'string' ? payload.detail : undefined;
      message = payload.error?.message ?? detail ?? payload.message ?? message;
    } catch {
      /* corps non JSON */
    }
    throw new ApiError(message, response.status);
  }
  // 204 (ou 202 sans corps) : rien à lire.
  const text = response.status === 204 ? '' : await response.text();
  return (text ? JSON.parse(text) : undefined) as T;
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

export interface WakeInfo {
  asleep: boolean; // le premier contrôle a échoué : l'API gratuite sortait de veille
  waitedMs: number;
}

// L'offre gratuite endort l'API après 15 min d'inactivité ; le réveil peut prendre 1 à 2 minutes.
// On interroge /health (réponse minuscule) jusqu'à ce que l'API réponde, au lieu de lancer de grosses requêtes qui expirent.
// Au plus ~2,5 min ; échoue ensuite avec un message explicite (jamais de données inventées).
export async function ensureAwake(signal?: AbortSignal, onAttempt?: (attempt: number) => void): Promise<WakeInfo> {
  const started = Date.now();
  const attempts = 8;
  for (let i = 1; i <= attempts; i += 1) {
    onAttempt?.(i);
    try {
      await request('/health', { timeoutMs: 15_000, signal });
      return { asleep: i > 1 || Date.now() - started > 4000, waitedMs: Date.now() - started };
    } catch (e) {
      if (e instanceof RequestAbortedError) throw e;
      if (i === attempts) break;
      await new Promise((resolve) => setTimeout(resolve, 3000));
    }
  }
  throw new ApiError(
    `Le serveur ne répond pas après ${Math.round((Date.now() - started) / 1000)} s. Il est peut-être en panne ou votre connexion est coupée.`,
    0,
  );
}
