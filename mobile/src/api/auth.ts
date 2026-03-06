import { apiRequest } from './client';
import type { AuthResponse, User } from '../types';

export async function verifyToken(token: string) {
  return apiRequest<AuthResponse & { uid?: string; email?: string }>('/auth/verify-token', {
    method: 'POST',
    body: { token },
  });
}

export async function login(username: string, password: string) {
  return apiRequest<AuthResponse>('/auth/login', {
    method: 'POST',
    body: { username, password },
  });
}

export async function register(body: {
  username: string;
  email: string;
  password: string;
  password_confirm: string;
  first_name?: string;
  last_name?: string;
  student_number?: string;
  programme?: string;
}) {
  return apiRequest<AuthResponse & { user: User }>('/auth/register', {
    method: 'POST',
    body,
  });
}

export async function refreshToken(token: string) {
  return apiRequest<AuthResponse>('/auth/refresh', {
    method: 'POST',
    token,
  });
}

export async function logout(token: string) {
  return apiRequest('/auth/logout', { method: 'POST', token });
}

export async function getProfile(token: string) {
  return apiRequest<{ user: User }>('/auth/profile', { method: 'GET', token });
}

export async function changePassword(
  token: string,
  current_password: string,
  new_password: string,
  new_password_confirm: string
) {
  return apiRequest('/auth/change-password', {
    method: 'POST',
    token,
    body: {
      current_password,
      new_password,
      new_password_confirm,
    },
  });
}
