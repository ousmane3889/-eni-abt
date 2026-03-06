import { API_BASE_URL } from './config';

export type Method = 'GET' | 'POST' | 'PUT' | 'DELETE';

export async function apiRequest<T>(
  path: string,
  options: {
    method?: Method;
    body?: object;
    token?: string | null;
    signal?: AbortSignal;
  } = {}
): Promise<{ data?: T; error?: string; status: number }> {
  const { method = 'GET', body, token, signal } = options;
  const url = path.startsWith('http') ? path : `${API_BASE_URL}${path}`;
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    Accept: 'application/json',
  };
  if (token) headers['Authorization'] = `Bearer ${token}`;

  try {
    const res = await fetch(url, {
      method,
      headers,
      body: body ? JSON.stringify(body) : undefined,
      signal,
    });
    const raw = await res.text();
    let data: unknown = {};
    try {
      data = raw ? JSON.parse(raw) : {};
    } catch (_) {
      if (!res.ok) return { status: res.status, error: raw?.slice(0, 200) || `Erreur ${res.status}` };
    }
    if (!res.ok) {
      return {
        status: res.status,
        error: (data as { error?: string }).error || `Erreur ${res.status}`,
      };
    }
    return { status: res.status, data: data as T };
  } catch (e) {
    const message = e instanceof Error ? e.message : 'Erreur réseau';
    const friendly =
      message.includes('fetch') || message.includes('network') || message.includes('Failed') || message.includes('request failed')
        ? `Serveur inaccessible. URL : ${API_BASE_URL}. Vérifiez : 1) Backend allumé (Flask ou docker compose up). 2) Même Wi‑Fi que le PC. 3) Dans mobile/.env : EXPO_PUBLIC_API_URL=http://IP_DU_PC:5000 si Flask tourne sur le port 5000 (sans Caddy), ou http://IP_DU_PC si Caddy écoute sur le port 80. 4) Pare-feu Windows : autoriser le port utilisé (5000 ou 80).`
        : message;
    return { status: 0, error: friendly };
  }
}
