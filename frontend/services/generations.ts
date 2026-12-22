import { endpoints } from '@/config/api';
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

export function generateImages(payload: ImageRequest) {
  return act(async () => {
    const raw = await request<{ data: { url: string }[] }>(endpoints.inference.images, {
      method: 'POST',
      json: payload,
    });
    return { urls: raw.data.map((d) => d.url) } satisfies ImageResponse;
  });
}

export function createVideo(payload: VideoRequest, referenceImage?: File | null) {
  return act(() => {
    if (referenceImage) {
      const form = new FormData();
      Object.entries(payload).forEach(([key, value]) => form.append(key, String(value)));
      form.append('reference_image', referenceImage);
      return request<VideoJob>(endpoints.inference.videos, { method: 'POST', formData: form });
    }
    return request<VideoJob>(endpoints.inference.videos, { method: 'POST', json: payload });
  });
}

export function getVideoJob(jobId: string) {
  return act(() => request<VideoJob>(endpoints.inference.videoJob(jobId)));
}
