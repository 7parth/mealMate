import { CheckCircle2 } from 'lucide-react';
import type { UIStrings } from '../../i18n';
import type { DabbaDropPoint, DabbaPlan } from '../../types';

interface DabbaPlanCardsProps {
  plans: DabbaPlan[];
  selectedPlanId: string | null;
  dropPoints: DabbaDropPoint[];
  selectedDropPointId: string | null;
  onSelectPlan: (plan: DabbaPlan) => void;
  t: UIStrings;
}

export default function DabbaPlanCards({
  plans,
  selectedPlanId,
  dropPoints,
  selectedDropPointId,
  onSelectPlan,
  t,
}: DabbaPlanCardsProps) {
  const activeDp =
    dropPoints.find((d) => d.id === selectedDropPointId) ?? dropPoints[0] ?? null;

  return (
    <div className="flex flex-col gap-3">
      {plans.slice(0, 3).map((plan, idx) => {
        const totalRs = Math.round(plan.total_paise / 100);
        const perMealRs = Math.round(plan.price_per_meal_paise / 100);
        const isSelected = selectedPlanId === plan.id;

        return (
          <div
            key={plan.id}
            role="button"
            tabIndex={0}
            onClick={() => onSelectPlan(plan)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                onSelectPlan(plan);
              }
            }}
            className={`bg-cream text-charcoal rounded-2xl p-5 shadow-lg border-2 transition-all cursor-pointer hover:border-terracotta/60 ${
              isSelected ? 'border-lettuce' : 'border-transparent'
            }`}
          >
            <div className="flex items-start justify-between gap-4">
              <div>
                <div className="flex flex-wrap items-center gap-2 mb-1">
                  {idx === 0 && (
                    <span className="text-[10px] font-sans uppercase tracking-widest px-2.5 py-0.5 rounded-full bg-butter text-charcoal font-bold">
                      Most Popular
                    </span>
                  )}
                  <span className="text-[11px] font-sans uppercase tracking-wider px-2.5 py-0.5 rounded-full bg-lettuce/15 text-lettuce-ink font-semibold inline-flex items-center gap-1">
                    <CheckCircle2 size={11} />
                    {plan.hygiene_badge === 'verified' ? t.dabba.verifiedKitchen : 'Pending'}
                  </span>
                  <span className="text-[11px] font-sans uppercase tracking-wider text-charcoal/65">
                    {t.dabba.plan.weekly}
                  </span>
                  <span className="text-[10px] font-sans uppercase tracking-wider px-2 py-0.5 rounded-full bg-charcoal/10 text-charcoal/70 font-semibold">
                    Simulated · Placeholder
                  </span>
                  <p className="text-[10px] font-sans text-charcoal/55 mt-0.5">
                  Placeholder demo pricing
                </p>
              </div>
                <h3 className="font-serif text-xl font-bold">{plan.kitchen_name}</h3>
                <p className="text-xs font-sans text-charcoal/70 mt-0.5">
                  {plan.days_per_week} {plan.meal_type === 'lunch' ? 'Lunches' : 'Dinners'}
                  {activeDp ? ` · ${activeDp.label}` : ''}
                </p>
                <p className="text-[10px] font-sans text-charcoal/55 mt-0.5">
                  Placeholder demo pricing
                </p>
              </div>

              <div className="text-right flex-shrink-0 tabular-nums">
                <p className="font-serif text-2xl font-bold leading-none">
                  ₹{perMealRs}
                  <span className="text-xs font-sans font-normal text-charcoal/65">/meal</span>
                </p>
                <p className="text-[11px] font-sans text-charcoal/75 mt-1">
                  ₹{totalRs}/wk ·{' '}
                  {plan.all_inclusive && (
                    <span className="font-semibold text-lettuce-ink uppercase tracking-wider">
                      {t.dabba.price.allInclusive}
                    </span>
                  )}
                </p>
                <p className="text-[10px] font-sans text-charcoal/55 mt-0.5">
                  Placeholder demo pricing
                </p>
              </div>
            </div>

            <p className="mt-2.5 text-[11px] font-sans text-charcoal/65">
              Pause or resume anytime · Zero platform fees
            </p>

            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                onSelectPlan(plan);
              }}
              className="mt-3 w-full min-h-[44px] bg-terracotta text-cream font-sans text-xs font-semibold uppercase tracking-widest py-3 rounded-full hover:bg-chocolate transition-colors"
            >
              {t.dabba.plan.select} →
            </button>
          </div>
        );
      })}
    </div>
  );
}
