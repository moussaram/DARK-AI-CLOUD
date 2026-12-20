import { endpoints } from '@/config/api';
import { act, request } from './api';

export function updateProfile(payload: { name: string; email: string }) {
  return act(() => request<void>(endpoints.account.profile, { method: 'PUT', json: payload }));
}

export function changePassword(payload: { currentPassword: string; newPassword: string }) {
  return act(() => request<void>(endpoints.account.password, { method: 'PUT', json: payload }));
}

export function updatePreferences(payload: Record<string, string | boolean>) {
  return act(() => request<void>(endpoints.account.preferences, { method: 'PUT', json: payload }));
}

export function deleteAccount() {
  return act(() => request<void>(endpoints.account.delete, { method: 'DELETE' }));
}

export function sendContactMessage(payload: { name: string; email: string; message: string }) {
  return act(() => request<void>(endpoints.support.contact, { method: 'POST', json: payload }));
}
