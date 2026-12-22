import { endpoints } from '@/config/api';
import { act, request, unavailable } from './api';

export function updateProfile(payload: { name: string; email: string }) {
  return act(() => request<void>(endpoints.account.profile, { method: 'PUT', json: payload }));
}

export function changePassword(payload: { currentPassword: string; newPassword: string }) {
  return act(() => request<void>(endpoints.account.password, { method: 'PUT', json: payload }));
}

export function updatePreferences(payload: Record<string, string | boolean>) {
  void payload;
  return act(async () => unavailable("L'enregistrement des préférences n'est pas encore disponible côté serveur."));
}

export function deleteAccount() {
  return act(() => request<void>(endpoints.account.delete, { method: 'DELETE' }));
}

export function sendContactMessage(payload: { name: string; email: string; message: string }) {
  void payload;
  return act(async () => unavailable("Le formulaire de contact n'est pas encore relié à un service d'envoi."));
}
