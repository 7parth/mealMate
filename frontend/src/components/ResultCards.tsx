"use client";

import type { PriceBreakdown } from "@/types";

interface Props {
  results: PriceBreakdown[];
  onSelect: (index: number) => void;
  disabled?: boolean;
}

const PLATFORM_BADGE: Record<string, string> = {
  swiggy: "bg-orange-100 text-orange-700 border-orange-200",
  zomato: "bg-red-100 text-red-700 border-red-200",
};

const PLATFORM_LABEL: Record<string, string> = {
  swiggy: "Swiggy (demo)",
  zomato: "Zomato (demo)",
};

const ORDINALS = ["1st", "2nd", "3rd"];

function rupees(val: number) {
  return `₹${val.toFixed(0)}`;
}

function Row({ label, value, highlight }: { label: string; value: string; highlight?: boolean }) {
  return (
    <div className={`flex justify-between text-xs ${highlight ? "font-semibold text-slate-900" : "text-slate-500"}`}>
      <span>{label}</span>
      <span>{value}</span>
    </div>
  );
}

export default function ResultCards({ results, onSelect, disabled }: Props) {
  if (!results.length) return null;

  return (
    <div className="flex flex-col gap-3">
      <p className="text-xs font-semibold text-slate-500 uppercase tracking-wide px-1">
        Best options
      </p>
      {results.map((r, i) => (
        <button
          key={i}
          onClick={() => onSelect(i)}
          disabled={disabled}
          className="w-full text-left bg-white border border-slate-200 rounded-2xl p-4 shadow-sm
            hover:border-indigo-400 hover:shadow-md active:scale-[0.99]
            transition-all duration-150 disabled:opacity-50 disabled:cursor-not-allowed"
        >
          {/* Header */}
          <div className="flex items-start justify-between gap-2 mb-3">
            <div>
              <span className="text-[10px] font-bold text-slate-400 mr-1">{ORDINALS[i]}</span>
              <span className="font-semibold text-slate-900 text-sm">{r.restaurant}</span>
            </div>
            <span className={`text-[10px] font-semibold px-2 py-0.5 rounded-full border ${PLATFORM_BADGE[r.platform] ?? "bg-slate-100 text-slate-600 border-slate-200"}`}>
              {PLATFORM_LABEL[r.platform] ?? r.platform}
            </span>
          </div>

          {/* Price breakdown */}
          <div className="flex flex-col gap-1 mb-3">
            <Row label={`${r.dish} × ${r.quantity}`} value={rupees(r.items_total)} />
            <Row label="Delivery" value={rupees(r.delivery_fee)} />
            <Row label="Platform fee" value={rupees(r.platform_fee)} />
            <Row label="Packaging" value={rupees(r.packaging_fee)} />
            <Row label="Tax (GST)" value={rupees(r.tax)} />
            {r.coupon_discount > 0 && (
              <Row label="Coupon 🎟" value={`−${rupees(r.coupon_discount)}`} />
            )}
            <div className="border-t border-slate-100 mt-1 pt-1">
              <Row label="Total" value={rupees(r.grand_total)} highlight />
            </div>
          </div>

          {/* Footer meta */}
          <div className="flex items-center gap-3 text-xs text-slate-400">
            <span>⏱ {r.delivery_time_minutes} min</span>
            <span>⭐ {r.rating.toFixed(1)}</span>
            <span className="ml-auto text-indigo-600 font-medium text-xs">Tap to add →</span>
          </div>
        </button>
      ))}
    </div>
  );
}
