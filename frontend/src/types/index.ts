// ── API shapes ────────────────────────────────────────────────────────────────

export interface CartItem {
  listing_id: number;
  platform: "swiggy" | "zomato";
  dish_name: string;
  restaurant_name: string;
  quantity: number;
  grand_total_rupees: number;
  breakdown: PriceBreakdown;
  person_name?: string | null;
}

export interface PriceBreakdown {
  platform: string;
  dish: string;
  restaurant: string;
  quantity: number;
  item_price: number;
  items_total: number;
  delivery_fee: number;
  platform_fee: number;
  packaging_fee: number;
  tax: number;
  coupon_discount: number;
  grand_total: number;
  delivery_time_minutes: number;
  rating: number;
  listing_id?: number;
}

export interface ChatResponse {
  session_id: string;
  response_text: string;
  search_results: PriceBreakdown[];
  cart: CartItem[];
  pending_confirmation: boolean;
  order_placed: boolean;
  order_id: number | null;
  state_snapshot: Record<string, unknown>;
}

export interface SessionResponse {
  session_id: string;
  language: string;
  status: string;
}

// ── UI state ──────────────────────────────────────────────────────────────────

export type MicState = "idle" | "listening" | "thinking" | "speaking";

export type Language = "en-IN" | "hi-IN" | "mr-IN";

export const LANGUAGE_LABELS: Record<Language, string> = {
  "en-IN": "English (IN)",
  "hi-IN": "Hindi",
  "mr-IN": "Marathi",
};
