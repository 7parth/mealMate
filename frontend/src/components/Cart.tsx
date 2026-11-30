"use client";

import type { CartItem } from "@/types";

interface Props {
  items: CartItem[];
  onConfirm: () => void;
  onClear: () => void;
  disabled?: boolean;
}

const PLATFORM_LABEL: Record<string, string> = {
  swiggy: "Swiggy (demo)",
  zomato: "Zomato (demo)",
};

function rupees(val: number) {
  return `₹${val.toFixed(0)}`;
}

export default function Cart({ items, onConfirm, onClear, disabled }: Props) {
  if (!items.length) return null;

  const total = items.reduce((s, i) => s + i.grand_total_rupees, 0);
  // All items on same platform? (enforced by backend, just display)
  const platforms = [...new Set(items.map((i) => i.platform))];
  const mixedPlatforms = platforms.length > 1;

  return (
    <div className="bg-white border border-slate-200 rounded-2xl shadow-sm overflow-hidden">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3 bg-slate-50 border-b border-slate-100">
        <span className="font-semibold text-slate-800 text-sm">🛒 Cart ({items.length})</span>
        <button
          onClick={onClear}
          disabled={disabled}
          className="text-xs text-red-500 hover:text-red-700 disabled:opacity-40"
        >
          Clear
        </button>
      </div>

      {/* Items */}
      <div className="divide-y divide-slate-50">
        {items.map((item, i) => (
          <div key={i} className="px-4 py-3 flex items-start gap-3">
            {item.person_name && (
              <span className="text-xs bg-indigo-50 text-indigo-700 rounded-full px-2 py-0.5 font-medium shrink-0">
                {item.person_name}
              </span>
            )}
            <div className="flex-1 min-w-0">
              <p className="text-sm font-medium text-slate-800 truncate">{item.dish_name}</p>
              <p className="text-xs text-slate-400">
                {item.restaurant_name} · {PLATFORM_LABEL[item.platform] ?? item.platform}
              </p>
              <p className="text-xs text-slate-400">Qty {item.quantity}</p>
            </div>
            <span className="text-sm font-semibold text-slate-900 shrink-0">
              {rupees(item.grand_total_rupees)}
            </span>
          </div>
        ))}
      </div>

      {/* Footer */}
      <div className="px-4 py-3 border-t border-slate-100 bg-slate-50">
        {mixedPlatforms && (
          <p className="text-xs text-amber-600 mb-2">
            ⚠️ Items from multiple platforms — please keep to one platform per order.
          </p>
        )}
        <div className="flex items-center justify-between mb-3">
          <span className="text-sm text-slate-600">Total</span>
          <span className="text-base font-bold text-slate-900">{rupees(total)}</span>
        </div>
        <button
          onClick={onConfirm}
          disabled={disabled || mixedPlatforms}
          className="w-full bg-indigo-600 hover:bg-indigo-700 text-white font-semibold
            rounded-xl py-2.5 text-sm transition-colors
            disabled:opacity-40 disabled:cursor-not-allowed"
        >
          Review & Confirm
        </button>
      </div>
    </div>
  );
}
