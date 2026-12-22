import type {
  AppLanguage,
  ChatResponse,
  DabbaDropPoint,
  DabbaPlan,
  DabbaSquad,
  DabbaSubscription,
  HealthResponse,
  MenuCartActionResponse,
  MenuCatalogResponse,
  RecommendationResponse,
  SessionResponse,
  SwiggyMcpAddressesResponse,
  SwiggyMcpCartResponse,
  SwiggyMcpSearchResponse,
} from './types';

const API_BASE = import.meta.env.VITE_API_URL || '/api';

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    credentials: 'include',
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

export function getSession(sessionId: string): Promise<SessionResponse> {
  return requestJson<SessionResponse>(`/sessions/${encodeURIComponent(sessionId)}`);
}

export function updateSessionLanguage(
  sessionId: string,
  language: AppLanguage
): Promise<{ session_id: string; language: string }> {
  return requestJson(`/sessions/${encodeURIComponent(sessionId)}/language`, {
    method: 'PATCH',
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
  alternatives?: string[],
  altConfidences?: number[],
  skipAsrCorrection?: boolean,
): Promise<ChatResponse> {
  return requestJson<ChatResponse>('/chat', {
    method: 'POST',
    signal,
    body: JSON.stringify({
      session_id: sessionId,
      message,
      ...(alternatives && alternatives.length > 0 ? { alternatives } : {}),
      ...(altConfidences && altConfidences.length > 0 ? { alt_confidences: altConfidences } : {}),
      ...(skipAsrCorrection ? { skip_asr_correction: true } : {}),
      ...(language ? { language } : {}),
      ...(simulatePlatformDown ? { simulate_platform_down: simulatePlatformDown } : {}),
      // Coordinates are sent in memory for distance ranking only; never stored server-side
      ...(coords ? { lat: coords.lat, lng: coords.lng } : {}),
    }),
  });
}

export async function transcribeServerAsr(
  audioBlob: Blob,
  sessionId?: string | null,
  language?: AppLanguage,
  options?: { provider?: 'local_whisper'; signal?: AbortSignal },
): Promise<{ transcript: string; alternatives: string[]; language: string; provider: string }> {
  const form = new FormData();
  form.append('file', audioBlob, 'utterance.webm');
  if (sessionId) form.append('session_id', sessionId);
  if (language) form.append('language', language);
  if (options?.provider) form.append('provider', options.provider);
  const res = await fetch(`${API_BASE}/asr/transcribe`, {
    method: 'POST',
    body: form,
    signal: options?.signal,
  });
  if (!res.ok) {
    throw new Error(`Server ASR failed (${res.status})`);
  }
  return res.json();
}

export async function logDevAudioSample(params: {
  audioBlob: Blob | null;
  alternatives: string[];
  confidences: number[];
  correctedText: string;
  trueTranscript?: string;
  language: AppLanguage;
  speakerId?: string;
  noiseEnv?: string;
}): Promise<void> {
  const form = new FormData();
  if (params.audioBlob) {
    form.append('file', params.audioBlob, 'utterance.webm');
  }
  form.append('alternatives_json', JSON.stringify(params.alternatives));
  form.append('confidences_json', JSON.stringify(params.confidences));
  form.append('corrected_text', params.correctedText);
  form.append('true_transcript', params.trueTranscript ?? '');
  form.append('language', params.language);
  form.append('speaker_id', params.speakerId ?? 'anon_1');
  form.append('noise_env', params.noiseEnv ?? 'quiet');
  await fetch(`${API_BASE}/asr/log`, { method: 'POST', body: form });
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

export function getSwiggyMcpAddresses(sessionId = 'default'): Promise<SwiggyMcpAddressesResponse> {
  return requestJson<SwiggyMcpAddressesResponse>(
    `/swiggy-mcp/addresses?session_id=${encodeURIComponent(sessionId)}`
  );
}

export function selectSwiggyMcpAddress(
  addressId: string,
  sessionId = 'default'
): Promise<SwiggyMcpAddressesResponse> {
  return requestJson<SwiggyMcpAddressesResponse>('/swiggy-mcp/addresses/select', {
    method: 'POST',
    body: JSON.stringify({ address_id: addressId, session_id: sessionId }),
  });
}

export function matchSwiggyMcpAddress(params: {
  query: string;
  sessionId?: string;
  lang?: string;
  lastQuery?: string;
  previousCart?: SwiggyMcpCartResponse['data'] | null;
}): Promise<{
  handled: boolean;
  response_text?: string;
  show_account_chips?: boolean;
  addresses?: SwiggyMcpAddressesResponse['addresses'];
  selected_address?: SwiggyMcpAddressesResponse['addresses'][number] | null;
  updated_search?: SwiggyMcpSearchResponse | null;
  updated_cart?: SwiggyMcpCartResponse | null;
}> {
  return requestJson('/swiggy-mcp/addresses/match', {
    method: 'POST',
    body: JSON.stringify({
      query: params.query,
      session_id: params.sessionId ?? 'default',
      lang: params.lang ?? 'en-IN',
      last_query: params.lastQuery ?? null,
      previous_cart: params.previousCart ?? null,
    }),
  });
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

// ── Campus Dabba endpoints (demo-only) ────────────────────────────────────────

export function getDabbaAvailability(): Promise<{ demo: boolean; live_mcp: boolean }> {
  return requestJson('/dabba/availability');
}

export function getDabbaPlans(campusZone?: string): Promise<{ plans: DabbaPlan[] }> {
  const qs = campusZone ? `?campus_zone=${encodeURIComponent(campusZone)}` : '';
  return requestJson(`/dabba/plans${qs}`);
}

export function subscribeDabba(params: {
  session_id: string;
  plan_id: string;
  drop_point_id: string;
}): Promise<{
  subscription_id: string;
  plan: DabbaPlan;
  drop_point: DabbaDropPoint;
  meals_remaining: number;
  total_paise: number;
  all_inclusive: boolean;
  included_components?: DabbaPlan['included_components'];
}> {
  return requestJson('/dabba/subscribe', {
    method: 'POST',
    body: JSON.stringify(params),
  });
}

export function getDabbaSubscription(
  sessionId: string
): Promise<{ subscription: DabbaSubscription | null }> {
  return requestJson(`/dabba/subscription?session_id=${encodeURIComponent(sessionId)}`);
}

export function pauseDabbaSubscription(
  sessionId: string
): Promise<{ subscription_id: string; status: string; meals_remaining: number }> {
  return requestJson('/dabba/subscription/pause', {
    method: 'POST',
    body: JSON.stringify({ session_id: sessionId }),
  });
}

export function getDabbaCredits(
  sessionId: string
): Promise<{ session_id: string; balance_paise: number; meals_remaining: number }> {
  return requestJson(`/dabba/credits?session_id=${encodeURIComponent(sessionId)}`);
}

export function topupDabbaCredits(
  sessionId: string,
  amountPaise: number
): Promise<{ session_id: string; balance_paise: number; meals_remaining: number }> {
  return requestJson('/dabba/credits/topup', {
    method: 'POST',
    body: JSON.stringify({ session_id: sessionId, amount_paise: amountPaise }),
  });
}

export function getDabbaMenu(
  planId: string,
  weekStart?: string,
  sessionId?: string
): Promise<{
  plan_id: string;
  week_start: string;
  menu: Record<string, string[]>;
  tallies: Record<string, number>;
  user_votes?: string[];
}> {
  const params = new URLSearchParams({ plan_id: planId });
  if (weekStart) params.set('week_start', weekStart);
  if (sessionId) params.set('session_id', sessionId);
  return requestJson(`/dabba/menu?${params.toString()}`);
}

export function voteDabbaMenu(params: {
  session_id: string;
  plan_id: string;
  item_key: string;
  week_start?: string;
}): Promise<{
  plan_id: string;
  week_start: string;
  item_key: string;
  action?: 'voted' | 'unvoted';
  tallies: Record<string, number>;
  user_votes?: string[];
}> {
  return requestJson('/dabba/vote', {
    method: 'POST',
    body: JSON.stringify(params),
  });
}

export function getDabbaDropPoints(
  campusZone?: string
): Promise<{ drop_points: DabbaDropPoint[] }> {
  const qs = campusZone ? `?campus_zone=${encodeURIComponent(campusZone)}` : '';
  return requestJson(`/dabba/drop-points${qs}`);
}

export function selectDabbaDropPoint(
  sessionId: string,
  dropPointId: string
): Promise<{ session_id: string; drop_point: DabbaDropPoint }> {
  return requestJson('/dabba/drop-point/select', {
    method: 'POST',
    body: JSON.stringify({ session_id: sessionId, drop_point_id: dropPointId }),
  });
}

export function createDabbaSquad(
  sessionId: string,
  dropPointId: string
): Promise<DabbaSquad> {
  return requestJson('/dabba/squad/create', {
    method: 'POST',
    body: JSON.stringify({ session_id: sessionId, drop_point_id: dropPointId }),
  });
}

export function joinDabbaSquad(sessionId: string, inviteCode: string): Promise<DabbaSquad> {
  return requestJson('/dabba/squad/join', {
    method: 'POST',
    body: JSON.stringify({ session_id: sessionId, invite_code: inviteCode }),
  });
}

export function getDabbaSquad(sessionId: string): Promise<{ squad: DabbaSquad | null }> {
  return requestJson(`/dabba/squad?session_id=${encodeURIComponent(sessionId)}`);
}

// ── Phone Identity ────────────────────────────────────────────────────────────

export interface IdentityClaimResponse {
  user_id: string;
  session_id: string;
  phone: string;
  display_name: string | null;
  migrated_from: string[];
}

export function claimIdentity(
  sessionId: string,
  phone: string,
  displayName?: string
): Promise<IdentityClaimResponse> {
  return requestJson('/identity/claim', {
    method: 'POST',
    body: JSON.stringify({
      session_id: sessionId,
      phone,
      ...(displayName?.trim() ? { display_name: displayName.trim() } : {}),
    }),
  });
}

export function getIdentityMe(sessionId: string): Promise<{
  user: { id: string; phone: string; display_name: string | null };
  subscription: Record<string, unknown> | null;
  credits: { balance_paise: number; meals_remaining: number } | null;
}> {
  return requestJson(`/identity/me?session_id=${encodeURIComponent(sessionId)}`);
}

// ── Phone OTP Authentication ──────────────────────────────────────────────────

export interface OtpRequestResponse {
  challenge_id: string;
  phone: string;
  expires_in_seconds: number;
  delivery_mode: 'demo' | 'sms';
  demo_otp?: string;
}

export interface AuthVerifyResponse {
  access_token: string;
  token_type: string;
  user: { id: string; phone: string; display_name: string | null };
  session_id: string;
  migrated_from: string[];
  preferences: Record<string, unknown>;
}

export function requestOtp(phone: string): Promise<OtpRequestResponse> {
  return requestJson('/auth/otp/request', {
    method: 'POST',
    body: JSON.stringify({ phone }),
  });
}

export function verifyOtp(params: {
  challenge_id: string;
  phone: string;
  code: string;
  session_id: string;
  display_name?: string;
}): Promise<AuthVerifyResponse> {
  return requestJson('/auth/otp/verify', {
    method: 'POST',
    body: JSON.stringify({
      challenge_id: params.challenge_id,
      phone: params.phone,
      code: params.code,
      session_id: params.session_id,
      ...(params.display_name?.trim() ? { display_name: params.display_name.trim() } : {}),
    }),
  });
}

export function getAuthMe(token?: string | null): Promise<{
  user: { id: string; phone: string; display_name: string | null };
  preferences: Record<string, unknown>;
  last_login_at: string | null;
}> {
  return requestJson('/auth/me', {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
}

export function updateAuthPreferences(
  preferences: Record<string, unknown>,
  token?: string | null
): Promise<{ user_id: string; preferences: Record<string, unknown> }> {
  return requestJson('/auth/preferences', {
    method: 'PATCH',
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    body: JSON.stringify({ preferences }),
  });
}

export function logoutAuth(): Promise<{ logged_out: boolean }> {
  return requestJson('/auth/logout', { method: 'POST' });
}

// ── Swiggy-Style Storefront Catalog & Direct Cart ─────────────────────────────

export function fetchMenuCatalog(
  params?: {
    diet?: 'veg' | 'non_veg';
    cuisine?: string;
    max_budget?: number;
    q?: string;
    session_id?: string;
    jain?: boolean;
    no_onion_garlic?: boolean;
    max_spice?: string;
    favorite_cuisines?: string[];
    lat?: number;
    lng?: number;
  },
  token?: string | null
): Promise<MenuCatalogResponse> {
  const sp = new URLSearchParams();
  if (params?.diet) sp.set('diet', params.diet);
  if (params?.cuisine && params.cuisine !== 'All') sp.set('cuisine', params.cuisine);
  if (params?.max_budget && params.max_budget > 0) {
    sp.set('max_budget', String(params.max_budget));
  }
  if (params?.q?.trim()) sp.set('q', params.q.trim());
  if (params?.session_id) sp.set('session_id', params.session_id);
  if (params?.jain) sp.set('jain', 'true');
  if (params?.no_onion_garlic) sp.set('no_onion_garlic', 'true');
  if (params?.max_spice) sp.set('max_spice', params.max_spice);
  if (params?.favorite_cuisines?.length) {
    sp.set('favorite_cuisines', params.favorite_cuisines.join(','));
  }
  if (params?.lat !== undefined && params?.lng !== undefined) {
    sp.set('lat', String(params.lat));
    sp.set('lng', String(params.lng));
  }
  const qs = sp.toString();
  return requestJson(`/menu${qs ? `?${qs}` : ''}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
}

export function fetchRecommendations(
  params?: {
    session_id?: string;
    craving?: string;
    veg_only?: boolean;
    jain?: boolean;
    no_onion_garlic?: boolean;
    max_budget?: number;
    spice_level?: string;
    favorite_cuisines?: string[];
    lat?: number;
    lng?: number;
    limit?: number;
  },
  token?: string | null
): Promise<RecommendationResponse> {
  const sp = new URLSearchParams();
  if (params?.session_id) sp.set('session_id', params.session_id);
  if (params?.craving) sp.set('craving', params.craving);
  if (params?.veg_only !== undefined) sp.set('veg_only', String(params.veg_only));
  if (params?.jain !== undefined) sp.set('jain', String(params.jain));
  if (params?.no_onion_garlic !== undefined) {
    sp.set('no_onion_garlic', String(params.no_onion_garlic));
  }
  if (params?.max_budget && params.max_budget > 0) {
    sp.set('max_budget', String(params.max_budget));
  }
  if (params?.spice_level) sp.set('spice_level', params.spice_level);
  if (params?.favorite_cuisines?.length) {
    sp.set('favorite_cuisines', params.favorite_cuisines.join(','));
  }
  if (params?.lat !== undefined && params?.lng !== undefined) {
    sp.set('lat', String(params.lat));
    sp.set('lng', String(params.lng));
  }
  if (params?.limit) sp.set('limit', String(params.limit));
  const qs = sp.toString();
  return requestJson(`/recommendations${qs ? `?${qs}` : ''}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
}

export function logFoodEvent(
  params: {
    session_id: string;
    event_type: 'view_breakdown' | 'add_to_cart' | 'order_confirmed' | 'search_click' | 'dismiss';
    listing_id: number;
    dish_name?: string;
    cuisine?: string;
    diet_type?: string;
    price_paise?: number;
  },
  token?: string | null
): Promise<{ recorded: boolean; meal_slot: string }> {
  return requestJson('/recommendations/event', {
    method: 'POST',
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    body: JSON.stringify(params),
  });
}

export function postMenuCartAction(
  params: {
    session_id: string;
    action: 'add' | 'inc' | 'dec' | 'remove' | 'replace' | 'clear';
    listing_id?: number;
    quantity?: number;
  },
  token?: string | null
): Promise<MenuCartActionResponse> {
  return requestJson('/menu/cart', {
    method: 'POST',
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    body: JSON.stringify(params),
  });
}
