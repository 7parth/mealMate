"use client";

import type { CartItem } from "@/types";

interface Props {
  items: CartItem[];
  address: string;
  onYes: () => void;
  onCancel: () => void;
  disabled?: boolean;
}

const PLATFORM_LABEL: Record<string, string> = {
  swiggy: "Swiggy (demo)",
  zomato: "Zomato (demo)",
};

function rupees(val: number) {
  return `₹${val.toFixed(2)}`;
}

export default function ConfirmView({ items, address, onYes, onCancel, disabled }: Props) {
  if (!items.length) return null;

  const platform = items[0]?.platform ?? "";
  const total = items.reduce((s, i) => s + i.grand_total_rupees, 0);

  return (
    <div className="bg-white border-2 border-indigo-200 rounded-2xl shadow-lg overflow-hidden">
      <div className="bg-indigo-50 px-4 py-3 border-b border-indigo-100">
        <p className="font-bold text-indigo-900 text-sm">Confirm your order</p>
        <p className="text-xs text-indigo-600 mt-0.5">
          {PLATFORM_LABEL[platform] ?? platform}
        </p>
      </div>

      <div className="px-4 py-3 divide-y divide-slate-50">
        {items.map((item, i) => (
          <div key={i} className="py-2 flex items-center gap-3">
            {item.person_name && (
              <span className="text-xs bg-indigo-50 text-indigo-700 rounded-full px-2 py-0.5 shrink-0">
                {item.person_name}
              </span>
            )}
            <div className="flex-1 min-w-0">
              <p className="text-sm font-medium text-slate-800">
                {item.quantity} × {item.dish_name}
              </p>
              <p className="text-xs text-slate-400">{item.restaurant_name}</p>
            </div>
            <span className="text-sm font-semibold">{rupees(item.grand_total_rupees)}</span>
          </div>
        ))}
      </div>

      <div className="px-4 pb-3 pt-1 border-t border-slate-100">
        <div className="flex justify-between text-sm mb-1">
          <span className="text-slate-500">Grand total</span>
          <span className="font-bold text-slate-900">{rupees(total)}</span>
        </div>
        <div className="flex items-start gap-1 text-xs text-slate-500 mb-4">
          <span className="shrink-0">📍</span>
          <span className="break-words">{address || "No address set"}</span>
        </div>

        <div className="flex gap-2">
          <button
            onClick={onCancel}
            disabled={disabled}
            className="flex-1 bg-slate-100 hover:bg-slate-200 text-slate-700 font-semibold
              rounded-xl py-2.5 text-sm transition-colors disabled:opacity-40"
          >
            Cancel
          </button>
          <button
            onClick={onYes}
            disabled={disabled}
            className="flex-2 flex-1 bg-indigo-600 hover:bg-indigo-700 text-white font-bold
              rounded-xl py-2.5 text-sm transition-colors disabled:opacity-40"
          >
            Yes, place order ✓
          </button>
        </div>
      </div>
    </div>
  );
}
