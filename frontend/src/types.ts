export type AppLanguage = 'en-IN' | 'hi-IN' | 'mr-IN';

export interface HealthResponse {
  status: string;
  llm_provider: string;
}

export interface SessionResponse {
  session_id: string;
  language: string;
  status: string;
  cart?: CartItem[];
  current_address?: string | null;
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

export interface AsrEdit {
  from: string;
  to: string;
  source: string;
  score: number;
}

export interface TurnTrace {
  trace_id: string;
  heard_text: string;
  corrected_text: string;
  nbest: Array<{ text: string; confidence?: number | null }>;
  asr_edits: AsrEdit[];
  path: 'planner' | 'rule_based';
  routed_intent?: string | null;
  plan?: { tool: string; args: Record<string, unknown> } | null;
  tool_calls: Array<{ tool: string; tier: string; decision: string }>;
  policy_decision?: string | null;
  confirmation?: Record<string, unknown> | null;
  fallback_reason?: string | null;
}

export interface ChatResponse {
  session_id: string;
  response_text: string;
  search_results: SearchResultItem[];
  cart: CartItem[];
  pending_confirmation: boolean;
  order_placed: boolean;
  order_id: number | null;
  original_text?: string | null;
  corrected_text?: string | null;
  edits?: AsrEdit[];
  trace?: TurnTrace | null;
  lang?: AppLanguage;
  mode?: MealMateMode;
  dabba_state?: {
    selected_plan_id?: string | null;
    subscription_id?: string | null;
    credits_balance_paise?: number;
    meals_remaining?: number;
    drop_point_id?: string | null;
    squad_id?: string | null;
  };
  state_snapshot: Record<string, unknown>;
}

export interface ChatMessage {
  role: 'user' | 'assistant';
  text: string;
  originalText?: string;
  edits?: AsrEdit[];
}

export interface SwiggyMcpAddress {
  id: string;
  addressLine: string;
  addressCategory?: string;
  addressTag?: string;
}

export interface SwiggyMcpAddressesResponse {
  addresses: SwiggyMcpAddress[];
  resolution?: {
    defaultAddressId?: string;
    resolutionSource?: string;
    needsUserClarification?: boolean;
  };
}

export interface SwiggyMcpMenuItem {
  name: string;
  price?: number;
  isVeg?: boolean;
  menu_item_id?: string;
  inStock?: number;
  restaurant_id?: string;
  restaurant_name?: string;
  rating?: string | number;
}

export interface SwiggyMcpSearchResponse {
  items: SwiggyMcpMenuItem[];
  query: string;
  totalItems?: number;
  hasMore?: boolean;
}

export interface SwiggyMcpCartResponse {
  data?: {
    cart_id?: string;
    restaurant?: { id?: string; name?: string; area?: string } | null;
    items?: Array<{
      menu_item_id: string;
      name: string;
      quantity: number;
      final_price: number;
    }>;
    pricing?: {
      item_total: number;
      delivery_charge: number;
      taxes_and_charges: number;
      to_pay: number;
    };
    offers?: {
      coupon_applied?: string | null;
      coupon_discount?: number;
    };
  };
}

export type MealMateMode = 'food_order' | 'dabba';

export interface DabbaIncludedComponents {
  kitchen_share_paise: number;
  logistics_paise: number;
  packaging_paise: number;
  tax_paise: number;
}

export interface DabbaPlan {
  id: string;
  kitchen_id: string;
  kitchen_name: string;
  campus_zone: string;
  hygiene_badge: 'verified' | 'pending';
  meal_type: 'lunch' | 'dinner';
  price_per_meal_paise: number;
  days_per_week: number;
  menu_json: Record<string, string[]>;
  all_inclusive: boolean;
  total_paise: number;
  included_components?: DabbaIncludedComponents | null;
}

export interface DabbaDropPoint {
  id: string;
  campus_zone: string;
  label: string;
  window_start: string;
  window_end: string;
}

export interface DabbaSubscription {
  subscription_id: string;
  plan_id: string;
  drop_point_id: string;
  start_date: string;
  end_date: string;
  meals_remaining: number;
  status: 'active' | 'paused' | 'cancelled';
  squad_id?: string | null;
  meal_type: 'lunch' | 'dinner';
  price_per_meal_paise: number;
  days_per_week: number;
  kitchen_name: string;
  drop_point_label: string;
  window_start: string;
  window_end: string;
}

export interface DabbaSquad {
  squad_id: string;
  invite_code: string;
  drop_point_id: string;
  members: string[];
}

export interface DabbaState {
  selectedPlanId: string | null;
  subscriptionId: string | null;
  creditsBalancePaise: number;
  mealsRemaining: number;
  dropPointId: string | null;
  squadId: string | null;
}

export interface CatalogMenuItem extends SearchResultItem {
  dish_id: number;
  restaurant_id: number;
  cuisine: string;
  locality: string;
  description: string;
  diet_type: 'veg' | 'non_veg';
  spice_level: string;
  calories?: number;
  protein_g?: number;
  jain_safe?: boolean;
  no_onion_garlic_safe?: boolean;
  meal_slots?: string[];
  mood_tags?: string[];
  reason?: string;
  reason_code?: string;
  score?: number;
}

export interface MenuCatalogResponse {
  platform: string;
  simulated: boolean;
  meal_slot?: string;
  cuisines: string[];
  items: CatalogMenuItem[];
  picked_for_you: CatalogMenuItem[];
}

export interface RecommendationResponse {
  meal_slot: string;
  items: CatalogMenuItem[];
  paired_addons: CatalogMenuItem[];
  total_eligible: number;
}

export interface MenuCartConflict {
  type: 'replace_cart';
  listing_id: number;
  quantity: number;
  current_restaurant: string;
  new_item: string;
  new_restaurant: string;
}

export interface MenuCartActionResponse {
  session_id: string;
  cart: CartItem[];
  conflict: MenuCartConflict | null;
  pending_question_type: string | null;
  grand_total_rupees: number;
}

export interface AgentActionStep {
  id: string;
  label: string;
  targetSelector?: string;
  status: 'pending' | 'active' | 'done';
  onCommit?: () => void;
}
