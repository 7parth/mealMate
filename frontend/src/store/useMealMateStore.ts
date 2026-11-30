import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import { temporal } from 'zundo';
import type { AppLanguage, CartItem, SearchResultItem } from '../types';

export interface FavouriteOrder {
  label: string;
  dish: string;
  address: string | null;
}

interface PrefsState {
  language: AppLanguage;
  usualAddress: string | null;
  vegOnly: boolean;
  jain: boolean;
  noOnionGarlic: boolean;
  defaultBudget: number | null;
  speechRate: number;
  favourites: FavouriteOrder[];
  setLanguage: (language: AppLanguage) => void;
  setUsualAddress: (address: string | null) => void;
  toggleVegOnly: () => void;
  toggleJain: () => void;
  toggleNoOnionGarlic: () => void;
  setDefaultBudget: (budget: number | null) => void;
  setSpeechRate: (rate: number) => void;
  addFavourite: (fav: FavouriteOrder) => void;
}

export const usePrefsStore = create<PrefsState>()(
  persist(
    (set) => ({
      language: 'en-IN',
      usualAddress: null,
      vegOnly: false,
      jain: false,
      noOnionGarlic: false,
      defaultBudget: null,
      speechRate: 1.0,
      favourites: [],
      setLanguage: (language) => set({ language }),
      setUsualAddress: (usualAddress) => set({ usualAddress }),
      toggleVegOnly: () => set((s) => ({ vegOnly: !s.vegOnly })),
      toggleJain: () => set((s) => ({ jain: !s.jain })),
      toggleNoOnionGarlic: () => set((s) => ({ noOnionGarlic: !s.noOnionGarlic })),
      setDefaultBudget: (defaultBudget) => set({ defaultBudget }),
      setSpeechRate: (speechRate) => set({ speechRate }),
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
    { name: 'mealmate-prefs-v1' }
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
