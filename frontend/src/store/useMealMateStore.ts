import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import { temporal } from 'zundo';
import type { AppLanguage, CartItem, DabbaState, MealMateMode, SearchResultItem } from '../types';

export interface FavouriteOrder {
  label: string;
  dish: string;
  address: string | null;
}

export interface SavedAddress {
  label: string;
  note?: string;
}

export interface AuthUser {
  id: string;
  phone: string;
  displayName: string | null;
}

const DEFAULT_DABBA_STATE: DabbaState = {
  selectedPlanId: null,
  subscriptionId: null,
  creditsBalancePaise: 0,
  mealsRemaining: 0,
  dropPointId: null,
  squadId: null,
};

interface PrefsState {
  language: AppLanguage;
  sessionId: string | null;
  authToken: string | null;
  user: AuthUser | null;
  usualAddress: string | null;
  savedAddresses: SavedAddress[];
  vegOnly: boolean;
  jain: boolean;
  noOnionGarlic: boolean;
  defaultBudget: number | null;
  spiceLevel: string | null;
  favoriteCuisines: string[];
  speechRate: number;
  asrMode: 'browser' | 'local_whisper';
  showActionFlow: boolean;
  liveMcpMode: boolean;
  selectedAddressId: string;
  mode: MealMateMode;
  dabbaState: DabbaState;
  favourites: FavouriteOrder[];
  setLanguage: (language: AppLanguage) => void;
  setUsualAddress: (address: string | null) => void;
  addSavedAddress: (label: string, note?: string) => void;
  toggleVegOnly: () => void;
  toggleJain: () => void;
  toggleNoOnionGarlic: () => void;
  setDefaultBudget: (budget: number | null) => void;
  setSpiceLevel: (spice: string | null) => void;
  toggleFavoriteCuisine: (cuisine: string) => void;
  setSpeechRate: (rate: number) => void;
  setAsrMode: (mode: 'browser' | 'local_whisper') => void;
  toggleShowActionFlow: () => void;
  setLiveMcpMode: (enabled: boolean) => void;
  setSelectedAddressId: (addressId: string) => void;
  setMode: (mode: MealMateMode) => void;
  toggleMode: () => void;
  setDabbaState: (patch: Partial<DabbaState>) => void;
  setSessionId: (id: string | null) => void;
  setAuthToken: (token: string | null) => void;
  setUser: (u: AuthUser | null) => void;
  hydratePreferences: (prefs: Record<string, unknown>) => void;
  clearUser: () => void;
  addFavourite: (fav: FavouriteOrder) => void;
}

const memoryFallbackStorage = (() => {
  const mem: Record<string, string> = {};
  return {
    getItem: (name: string) => {
      try {
        return window.localStorage.getItem(name);
      } catch {
        return mem[name] ?? null;
      }
    },
    setItem: (name: string, value: string) => {
      try {
        window.localStorage.setItem(name, value);
      } catch {
        mem[name] = value;
      }
    },
    removeItem: (name: string) => {
      try {
        window.localStorage.removeItem(name);
      } catch {
        delete mem[name];
      }
    },
  };
})();

export const usePrefsStore = create<PrefsState>()(
  persist(
    (set) => ({
      language: 'en-IN',
      sessionId: null,
      authToken: null,
      user: null,
      usualAddress: null,
      savedAddresses: [{ label: 'Hostel' }, { label: 'Home' }, { label: 'Office' }],
      vegOnly: false,
      jain: false,
      noOnionGarlic: false,
      defaultBudget: null,
      spiceLevel: null,
      favoriteCuisines: [],
      speechRate: 1.0,
      asrMode: 'browser',
      showActionFlow: true,
      liveMcpMode: false,
      selectedAddressId: '',
      mode: 'food_order',
      dabbaState: { ...DEFAULT_DABBA_STATE },
      favourites: [],
      setLanguage: (language) => set({ language }),
      setUsualAddress: (usualAddress) =>
        set((s) => {
          if (!usualAddress) return { usualAddress };
          const existing = s.savedAddresses.find(
            (a) => a.label.toLowerCase() === usualAddress.toLowerCase()
          );
          const rest = s.savedAddresses.filter(
            (a) => a.label.toLowerCase() !== usualAddress.toLowerCase()
          );
          return {
            usualAddress,
            savedAddresses: [existing ?? { label: usualAddress }, ...rest],
          };
        }),
      addSavedAddress: (label, note) =>
        set((s) => {
          const clean = label.trim();
          if (!clean) return s;
          const rest = s.savedAddresses.filter(
            (a) => a.label.toLowerCase() !== clean.toLowerCase()
          );
          return {
            usualAddress: clean,
            savedAddresses: [{ label: clean, note: note?.trim() || undefined }, ...rest],
          };
        }),
      toggleVegOnly: () => set((s) => ({ vegOnly: !s.vegOnly })),
      toggleJain: () => set((s) => ({ jain: !s.jain })),
      toggleNoOnionGarlic: () => set((s) => ({ noOnionGarlic: !s.noOnionGarlic })),
      setDefaultBudget: (defaultBudget) => set({ defaultBudget }),
      setSpiceLevel: (spiceLevel) => set({ spiceLevel }),
      toggleFavoriteCuisine: (cuisine) =>
        set((s) => {
          const exists = s.favoriteCuisines.some(
            (c) => c.toLowerCase() === cuisine.toLowerCase()
          );
          return {
            favoriteCuisines: exists
              ? s.favoriteCuisines.filter((c) => c.toLowerCase() !== cuisine.toLowerCase())
              : [...s.favoriteCuisines, cuisine],
          };
        }),
      setSpeechRate: (speechRate) => set({ speechRate }),
      setAsrMode: (asrMode) => set({ asrMode }),
      toggleShowActionFlow: () => set((s) => ({ showActionFlow: !s.showActionFlow })),
      setLiveMcpMode: (liveMcpMode) => set({ liveMcpMode }),
      setSelectedAddressId: (selectedAddressId) => set({ selectedAddressId }),
      setMode: (mode) => set({ mode }),
      toggleMode: () =>
        set((s) => ({ mode: s.mode === 'food_order' ? 'dabba' : 'food_order' })),
      setDabbaState: (patch) =>
        set((s) => ({ dabbaState: { ...s.dabbaState, ...patch } })),
      setSessionId: (id) =>
        set((s) => ({
          sessionId: id,
          dabbaState: id === null ? { ...DEFAULT_DABBA_STATE } : s.dabbaState,
        })),
      setAuthToken: (authToken) => set({ authToken }),
      setUser: (user) => set({ user }),
      hydratePreferences: (prefs) =>
        set((s) => ({
          vegOnly: typeof prefs.vegOnly === 'boolean' ? prefs.vegOnly : s.vegOnly,
          jain: typeof prefs.jain === 'boolean' ? prefs.jain : s.jain,
          noOnionGarlic:
            typeof prefs.noOnionGarlic === 'boolean' ? prefs.noOnionGarlic : s.noOnionGarlic,
          defaultBudget:
            typeof prefs.defaultBudget === 'number' || prefs.defaultBudget === null
              ? (prefs.defaultBudget as number | null)
              : s.defaultBudget,
          spiceLevel:
            typeof prefs.spiceLevel === 'string' || prefs.spiceLevel === null
              ? (prefs.spiceLevel as string | null)
              : s.spiceLevel,
          favoriteCuisines: Array.isArray(prefs.favoriteCuisines)
            ? (prefs.favoriteCuisines as string[])
            : s.favoriteCuisines,
          usualAddress:
            typeof prefs.usualAddress === 'string' || prefs.usualAddress === null
              ? (prefs.usualAddress as string | null)
              : s.usualAddress,
          savedAddresses: Array.isArray(prefs.savedAddresses)
            ? (prefs.savedAddresses as SavedAddress[])
            : s.savedAddresses,
          showActionFlow:
            typeof prefs.showActionFlow === 'boolean'
              ? prefs.showActionFlow
              : s.showActionFlow,
        })),
      clearUser: () =>
        set({
          user: null,
          authToken: null,
          sessionId: null,
          mode: 'food_order',
          dabbaState: { ...DEFAULT_DABBA_STATE },
        }),
      addFavourite: (fav) =>
        set((s) => ({
          favourites: [
            fav,
            ...s.favourites.filter(
              (f) => f.label.toLowerCase() !== fav.label.toLowerCase()
            ),
          ].slice(0, 8),
        })),
    }),
    {
      name: 'mealmate-prefs-v1',
      storage: {
        getItem: (n) => {
          const v = memoryFallbackStorage.getItem(n);
          return v ? JSON.parse(v) : null;
        },
        setItem: (n, v) => memoryFallbackStorage.setItem(n, JSON.stringify(v)),
        removeItem: (n) => memoryFallbackStorage.removeItem(n),
      },
    }
  )
);

interface CartSessionState {
  cart: CartItem[];
  results: SearchResultItem[];
  pendingConfirm: boolean;
  setCartState: (
    cart: CartItem[],
    results?: SearchResultItem[],
    pendingConfirm?: boolean
  ) => void;
  clearCartState: () => void;
}

export const useCartStore = create<CartSessionState>()(
  temporal(
    (set) => ({
      cart: [],
      results: [],
      pendingConfirm: false,
      setCartState: (cart, results, pendingConfirm) =>
        set((s) => ({
          cart,
          results: results ?? s.results,
          pendingConfirm: pendingConfirm ?? s.pendingConfirm,
        })),
      clearCartState: () => set({ cart: [], results: [], pendingConfirm: false }),
    }),
    { limit: 15 }
  )
);
