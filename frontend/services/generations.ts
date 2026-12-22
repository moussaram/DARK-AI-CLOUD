import { API_BASE_URL, endpoints } from '@/config/api';
import type {
  ChatRequest,
  ChatResponse,
  ImageRequest,
  ImageResponse,
  VideoJob,
  VideoRequest,
} from '@/types';
import { act, request } from './api';

// Ces appels ne produisent JAMAIS de résultat simulé : en mode démo ils lèvent
// BackendNotConnectedError et l'interface l'affiche comme tel.

export function sendChat(payload: ChatRequest) {
  return act(async () => {
    // Réponse au format OpenAI ; stream désactivé pour ce playground.
    const raw = await request<{ choices: { message: { content: string } }[] }>(
      endpoints.inference.chat,
      { method: 'POST', json: { ...payload, stream: false } },
    );
    const content = raw.choices[0]?.message.content ?? '';
    return { content } satisfies ChatResponse;
  });
}

interface BackendJob {
  job_id: string;
  status: VideoJob['status'] | 'cancelled';
  error: string | null;
  files: string[];
  url: string | null;
}

const absolute = (path: string) => `${API_BASE_URL}${path}`;
const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));
const IMAGE_POLL_MS = 2000;
const IMAGE_MAX_WAIT_MS = 10 * 60 * 1000;

const toVideoJob = (job: BackendJob): VideoJob => ({
  job_id: job.job_id,
  status: job.status === 'cancelled' ? 'failed' : job.status,
  url: job.url ? absolute(job.url) : undefined,
  error: job.error ?? undefined,
});

// Une image est une tâche asynchrone : on la crée puis on l'interroge jusqu'à son terme.
export function generateImages(payload: ImageRequest) {
  return act(async () => {
    let job = await request<BackendJob>(endpoints.inference.images, { method: 'POST', json: payload });
    const deadline = Date.now() + IMAGE_MAX_WAIT_MS;
    while (job.status === 'queued' || job.status === 'running') {
      if (Date.now() > deadline) throw new Error("La génération prend trop de temps : réessayez plus tard.");
      await sleep(IMAGE_POLL_MS);
      job = await request<BackendJob>(endpoints.inference.imageJob(job.job_id));
    }
    if (job.status !== 'completed') {
      throw new Error(`La génération a échoué (${job.error ?? 'erreur inconnue'}). Aucun crédit n'a été débité.`);
    }
    return { urls: job.files.map(absolute) } satisfies ImageResponse;
  });
}

export function createVideo(payload: VideoRequest, referenceImage?: File | null) {
  return act(async () => {
    if (referenceImage) {
      throw new Error("L'image de référence n'est pas encore prise en charge par le serveur.");
    }
    return toVideoJob(
      await request<BackendJob>(endpoints.inference.videos, { method: 'POST', json: payload }),
    );
  });
}

export function getVideoJob(jobId: string) {
  return act(async () => toVideoJob(await request<BackendJob>(endpoints.inference.videoJob(jobId))));
}
