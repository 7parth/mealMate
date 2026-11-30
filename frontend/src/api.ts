import type {
  AppLanguage,
  ChatResponse,
  HealthResponse,
  SessionResponse,
  SwiggyMcpAddressesResponse,
  SwiggyMcpCartResponse,
  SwiggyMcpSearchResponse,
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

// ── Live Swiggy MCP (search & cart only) ────────────────────────────────────

export function getSwiggyMcpStatus(): Promise<{ connected: boolean }> {
  return requestJson<{ connected: boolean }>('/swiggy-mcp/status');
}

export function startSwiggyMcpAuth(): Promise<{ authorize_url: string; state: string }> {
  const redirectUri = `${window.location.origin}/api/swiggy-mcp/auth/callback`;
  return requestJson<{ authorize_url: string; state: string }>(
    `/swiggy-mcp/auth/start?redirect_uri=${encodeURIComponent(redirectUri)}`
  );
}

export function logoutSwiggyMcp(): Promise<{ connected: boolean }> {
  return requestJson<{ connected: boolean }>('/swiggy-mcp/auth/logout', {
    method: 'POST',
  });
}

export function getSwiggyMcpAddresses(): Promise<SwiggyMcpAddressesResponse> {
  return requestJson<SwiggyMcpAddressesResponse>('/swiggy-mcp/addresses');
}

export function searchSwiggyMcpMenu(
  query: string,
  addressId: string
): Promise<SwiggyMcpSearchResponse> {
  return requestJson<SwiggyMcpSearchResponse>('/swiggy-mcp/search', {
    method: 'POST',
    body: JSON.stringify({ query, address_id: addressId }),
  });
}

export function addSwiggyMcpCartItem(params: {
  restaurantId: string;
  restaurantName: string;
  addressId: string;
  menuItemId: string;
  quantity?: number;
}): Promise<SwiggyMcpCartResponse> {
  return requestJson<SwiggyMcpCartResponse>('/swiggy-mcp/cart/add', {
    method: 'POST',
    body: JSON.stringify({
      restaurant_id: params.restaurantId,
      restaurant_name: params.restaurantName,
      address_id: params.addressId,
      menu_item_id: params.menuItemId,
      quantity: params.quantity ?? 1,
    }),
  });
}

export function getSwiggyMcpCart(addressId: string): Promise<SwiggyMcpCartResponse> {
  return requestJson<SwiggyMcpCartResponse>(
    `/swiggy-mcp/cart?address_id=${encodeURIComponent(addressId)}`
  );
}

export function flushSwiggyMcpCart(): Promise<unknown> {
  return requestJson('/swiggy-mcp/cart/flush', { method: 'POST' });
}
