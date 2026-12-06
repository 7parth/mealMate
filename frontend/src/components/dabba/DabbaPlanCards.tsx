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
      {plans.slice(0, 3).map((plan) => {
        const totalRs = Math.round(plan.total_paise / 100);
        const perMealRs = Math.round(plan.price_per_meal_paise / 100);
        const isSelected = selectedPlanId === plan.id;

        return (
          <div
            key={plan.id}
            className={`bg-cream text-charcoal rounded-2xl p-5 shadow-lg border-2 transition-colors ${
              isSelected ? 'border-lettuce' : 'border-transparent'
            }`}
          >
            <div className="flex items-start justify-between gap-4">
              <div>
                <div className="flex items-center gap-2 mb-1">
                  <span className="text-[10px] font-sans uppercase tracking-widest px-2 py-0.5 rounded-full bg-lettuce/15 text-lettuce font-semibold inline-flex items-center gap-1">
                    <CheckCircle2 size={11} />
                    {plan.hygiene_badge === 'verified' ? t.dabba.verifiedKitchen : 'Pending'}
                  </span>
                  <span className="text-[10px] font-sans uppercase tracking-wider text-charcoal/55">
                    {t.dabba.plan.weekly}
                  </span>
                </div>
                <h3 className="font-serif text-xl font-bold">{plan.kitchen_name}</h3>
                <p className="text-xs font-sans text-charcoal/70 mt-0.5">
                  {plan.days_per_week} {plan.meal_type === 'lunch' ? 'Lunches' : 'Dinners'} · ₹{perMealRs}/meal
                  {activeDp ? ` · ${activeDp.label}` : ''}
                </p>
              </div>

              <div className="text-right flex-shrink-0">
                <p className="font-serif text-2xl font-bold">
                  ₹{totalRs}
                </p>
                {plan.all_inclusive && (
                  <span className="inline-block text-[10px] font-sans font-semibold text-lettuce uppercase tracking-wider">
                    {t.dabba.price.allInclusive}
                  </span>
                )}
              </div>
            </div>

            <button
              type="button"
              onClick={() => onSelectPlan(plan)}
              className="mt-4 w-full bg-terracotta text-cream font-sans text-xs font-semibold uppercase tracking-widest py-3 rounded-full hover:bg-chocolate transition-colors"
            >
              {t.dabba.plan.select} →
            </button>
          </div>
        );
      })}
    </div>
  );
}
