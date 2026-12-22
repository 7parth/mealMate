import { useState } from 'react';
import type { UIStrings } from '../../i18n';
import type { DabbaDropPoint, DabbaPlan } from '../../types';

interface DabbaCheckoutSheetProps {
  plan: DabbaPlan | null;
  dropPoint: DabbaDropPoint | null;
  mealsRemaining: number;
  submitting?: boolean;
  onConfirmSubscribe: () => void;
  onBack?: () => void;
  t: UIStrings;
}

export default function DabbaCheckoutSheet({
  plan,
  dropPoint,
  mealsRemaining,
  submitting = false,
  onConfirmSubscribe,
  onBack,
  t,
}: DabbaCheckoutSheetProps) {
  const [showIncluded, setShowIncluded] = useState(false);

  if (!plan) return null;

  const totalRs = Math.round(plan.total_paise / 100);
  const comp = plan.included_components;

  return (
    <div className="bg-cream text-charcoal rounded-2xl p-5 shadow-lg border-2 border-butter">
      {onBack && (
        <button
          type="button"
          onClick={onBack}
          className="text-xs font-sans font-semibold text-terracotta hover:underline mb-3 inline-flex items-center gap-1"
        >
          ← Change plan
        </button>
      )}
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-[10px] font-sans uppercase tracking-widest text-terracotta font-semibold">
            {t.dabba.title}
          </p>
          <h3 className="font-serif text-xl font-bold">{plan.kitchen_name}</h3>
          {dropPoint && (
            <p className="text-xs font-sans text-charcoal/70 mt-0.5">
              {dropPoint.label} · {dropPoint.window_start}–{dropPoint.window_end}
            </p>
          )}
          <p className="text-xs font-sans text-charcoal/70 mt-0.5">
            {mealsRemaining || plan.days_per_week} {t.dabba.subscription.mealsLeft}
          </p>
        </div>

        <div className="text-right tabular-nums">
          <p className="font-serif text-3xl font-bold">₹{totalRs}</p>
          <p className="text-[11px] font-sans text-lettuce-ink font-semibold">
            {t.dabba.price.allInclusive}
          </p>
          <p className="text-[10px] font-sans text-charcoal/55 mt-0.5">
            Simulated · Placeholder pricing
          </p>
        </div>
      </div>

      <p className="mt-3 text-xs font-sans text-lettuce-ink font-medium">
        {t.dabba.checkout.reassurance}
      </p>

      {plan.all_inclusive && comp && (
        <div className="mt-2">
          <button
            type="button"
            onClick={() => setShowIncluded((v) => !v)}
            className="text-xs font-sans underline text-terracotta hover:opacity-80"
          >
            {t.dabba.price.whatsIncluded}
          </button>

          {showIncluded && (
            <div className="mt-2 rounded-xl bg-charcoal/5 p-3 text-xs font-sans text-charcoal/80">
              Your price covers: kitchen ₹{Math.round(comp.kitchen_share_paise / 100)} ·
              logistics ₹{Math.round(comp.logistics_paise / 100)} ·
              packaging ₹{Math.round(comp.packaging_paise / 100)} ·
              taxes ₹{Math.round(comp.tax_paise / 100)} — {t.dabba.price.whatsIncludedNote}
            </div>
          )}
        </div>
      )}

      <button
        type="button"
        disabled={submitting}
        onClick={onConfirmSubscribe}
        className="mt-4 w-full min-h-[44px] bg-lettuce text-cream font-sans text-xs font-semibold uppercase tracking-widest py-3 rounded-full hover:opacity-90 disabled:opacity-45 transition-opacity"
      >
        {t.dabba.checkout.confirmSubscribe}
      </button>
    </div>
  );
}
