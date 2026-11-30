import type { CartItem, ChatResponse, PriceBreakdown, SessionResponse } from "@/types";

const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    const text = await res.text().catch(() => res.statusText);
    throw new Error(`API ${res.status}: ${text}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  createSession: (language: string) =>
    request<SessionResponse>("/sessions", {
      method: "POST",
      body: JSON.stringify({ language }),
    }),

  chat: (
    session_id: string,
    message: string,
    simulate_platform_down?: string
  ) =>
    request<ChatResponse>("/chat", {
      method: "POST",
      body: JSON.stringify({ session_id, message, simulate_platform_down }),
    }),

  getOrder: (order_id: number) =>
    request<{ id: number; grand_total_rupees: number; platform: string }>(
      `/orders/${order_id}`
    ),
};
