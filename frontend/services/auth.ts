import { endpoints } from '@/config/api';
import { demoUser } from '@/mocks/account';
import type { ServiceResult, UserProfile } from '@/types';
import { act, read, request } from './api';

export interface RegisterPayload {
  name: string;
  email: string;
  password: string;
}

export interface LoginPayload {
  email: string;
  password: string;
}

// L'authentification réelle (hachage, session, jetons) est entièrement gérée par le backend.
export function register(payload: RegisterPayload) {
  return act(() => request<UserProfile>(endpoints.auth.register, { method: 'POST', json: payload }));
}

export function login(payload: LoginPayload) {
  return act(() => request<UserProfile>(endpoints.auth.login, { method: 'POST', json: payload }));
}

export function forgotPassword(email: string) {
  return act(() => request<void>(endpoints.auth.forgotPassword, { method: 'POST', json: { email } }));
}

export function resetPassword(token: string, password: string) {
  return act(() =>
    request<void>(endpoints.auth.resetPassword, { method: 'POST', json: { token, password } }),
  );
}

export function getCurrentUser(): Promise<ServiceResult<UserProfile>> {
  return read(
    () => request<UserProfile>(endpoints.auth.me),
    () => demoUser,
  );
}

export function logout() {
  return act(() => request<void>(endpoints.auth.logout, { method: 'POST' }));
}
