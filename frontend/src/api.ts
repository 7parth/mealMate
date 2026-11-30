import type {
  AppLanguage,
  ChatResponse,
  HealthResponse,
  SessionResponse,
} from './types';

const API_BASE = import.meta.env.VITE_API_URL || '/api';

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers ?? {}),
    },
  });
  if (!res.ok) {
    const text = await res.text().catch(() => res.statusText);
    throw new Error(`API ${res.status}: ${text}`);
  }
  return res.json() as Promise<T>;
}

export function getHealth(): Promise<HealthResponse> {
  return requestJson<HealthResponse>('/health');
}

export function createSession(language: AppLanguage): Promise<SessionResponse> {
  return requestJson<SessionResponse>('/sessions', {
    method: 'POST',
    body: JSON.stringify({ language }),
  });
}

export function sendChatTurn(
  sessionId: string,
  message: string,
  simulatePlatformDown?: 'swiggy' | null,
  coords?: { lat: number; lng: number } | null,
  signal?: AbortSignal,
  language?: AppLanguage,
): Promise<ChatResponse> {
  return requestJson<ChatResponse>('/chat', {
    method: 'POST',
    signal,
    body: JSON.stringify({
      session_id: sessionId,
      message,
      ...(language ? { language } : {}),
      ...(simulatePlatformDown ? { simulate_platform_down: simulatePlatformDown } : {}),
      // Coordinates are sent in memory for distance ranking only; never stored server-side
      ...(coords ? { lat: coords.lat, lng: coords.lng } : {}),
    }),
  });
}

export async function speakWithSarvam(
  text: string,
  languageCode: AppLanguage,
  signal?: AbortSignal,
): Promise<Blob | null> {
  try {
    const res = await fetch(`${API_BASE}/sarvam/speak`, {
      method: 'POST',
      signal,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text, language_code: languageCode }),
    });
    if (!res.ok || res.status === 204) return null;
    return await res.blob();
  } catch {
    return null;
  }
}
