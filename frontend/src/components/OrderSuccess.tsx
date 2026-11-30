"use client";

interface Props {
  orderId: number;
  total: number;
  platform: string;
  address: string;
  onReset: () => void;
}

const PLATFORM_LABEL: Record<string, string> = {
  swiggy: "Swiggy (demo)",
  zomato: "Zomato (demo)",
};

export default function OrderSuccess({ orderId, total, platform, address, onReset }: Props) {
  return (
    <div className="bg-emerald-50 border-2 border-emerald-200 rounded-2xl p-6 text-center shadow-lg">
      <div className="text-5xl mb-3">🎉</div>
      <h2 className="text-lg font-bold text-emerald-900 mb-1">Order placed! (demo)</h2>
      <p className="text-sm text-emerald-700 mb-4">
        No real order was submitted — this is a prototype.
      </p>
      <div className="bg-white rounded-xl p-3 mb-4 text-left space-y-1 text-sm border border-emerald-100">
        <div className="flex justify-between">
          <span className="text-slate-500">Order #</span>
          <span className="font-semibold">{orderId}</span>
        </div>
        <div className="flex justify-between">
          <span className="text-slate-500">Platform</span>
          <span className="font-semibold">{PLATFORM_LABEL[platform] ?? platform}</span>
        </div>
        <div className="flex justify-between">
          <span className="text-slate-500">Total</span>
          <span className="font-semibold">₹{total.toFixed(2)}</span>
        </div>
        <div className="flex gap-1 text-xs text-slate-500 pt-1">
          <span>📍</span>
          <span className="break-words">{address}</span>
        </div>
      </div>
      <button
        onClick={onReset}
        className="w-full bg-emerald-600 hover:bg-emerald-700 text-white font-bold
          rounded-xl py-2.5 text-sm transition-colors"
      >
        Start a new order
      </button>
    </div>
  );
}
