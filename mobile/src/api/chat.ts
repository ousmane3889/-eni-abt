import { apiRequest } from './client';
import type { ChatMessage } from '../types';

export interface ConfigResponse {
  api_configured?: boolean;
}

export interface TimeResponse {
  server_epoch_ms?: number;
}

export interface ChatResponse {
  reply?: string;
  response_time?: number;
  model_used?: string;
}

export async function getConfig() {
  return apiRequest<ConfigResponse>('/api/config', { method: 'GET' });
}

export async function getServerTime() {
  return apiRequest<TimeResponse>('/api/time', { method: 'GET' });
}

export async function sendChat(token: string | null, messages: ChatMessage[]) {
  return apiRequest<ChatResponse>('/api/chat', {
    method: 'POST',
    token,
    body: { messages },
  });
}

/**
 * Chat en mode non-streamé (réponse complète).
 * Pour le streaming (SSE), une implémentation avec fetch + ReadableStream
 * peut être ajoutée plus tard.
 */
export async function sendChatStream(
  token: string | null,
  messages: ChatMessage[],
  onChunk?: (text: string) => void
): Promise<{ data?: ChatResponse; error?: string; status: number }> {
  if (!onChunk) {
    return sendChat(token, messages);
  }
  const { API_BASE_URL } = await import('./config');
  const url = `${API_BASE_URL}/api/chat`;
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    Accept: 'application/json',
  };
  if (token) headers['Authorization'] = `Bearer ${token}`;
  const res = await fetch(url, {
    method: 'POST',
    headers,
    body: JSON.stringify({ messages }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    return {
      status: res.status,
      error: (data as { error?: string }).error || `Erreur ${res.status}`,
    };
  }
  const reply = (data as ChatResponse).reply;
  if (reply && onChunk) onChunk(reply);
  return { status: res.status, data: data as ChatResponse };
}
