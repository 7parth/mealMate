export type AppLanguage = 'en-IN' | 'hi-IN' | 'mr-IN';

export interface HealthResponse {
  status: string;
  llm_provider: string;
}

export interface SessionResponse {
  session_id: string;
  language: string;
  status: string;
}

export interface SearchResultItem {
  listing_id: number;
  platform: 'swiggy' | string;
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
  distance_km?: number | null;
}

export interface CartItem {
  listing_id: number;
  platform: string;
  dish_name: string;
  restaurant_name: string;
  quantity: number;
  grand_total_rupees: number;
  breakdown: Record<string, number>;
  person_name?: string | null;
}

export interface ChatResponse {
  session_id: string;
  response_text: string;
  search_results: SearchResultItem[];
  cart: CartItem[];
  pending_confirmation: boolean;
  order_placed: boolean;
  order_id: number | null;
  state_snapshot: Record<string, unknown>;
}

export interface ChatMessage {
  role: 'user' | 'assistant';
  text: string;
}
