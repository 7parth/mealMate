import { CalendarClock } from 'lucide-react';
import type { UIStrings } from '../../i18n';
import type { DabbaDropPoint, DabbaPlan, DabbaSubscription } from '../../types';

interface DabbaSubscriptionCardProps {
  subscription: DabbaSubscription | null;
  plan?: DabbaPlan;
  dropPoint?: DabbaDropPoint;
  onTogglePause: () => void;
  t: UIStrings;
}

export default function DabbaSubscriptionCard({
  subscription,
  plan,
  dropPoint,
  onTogglePause,
  t,
}: DabbaSubscriptionCardProps) {
  if (!subscription) return null;

  const isPaused = subscription.status === 'paused';

  return (
    <div className="bg-cream text-charcoal rounded-2xl p-5 shadow-lg border-2 border-lettuce flex flex-col gap-3">
      <div className="flex items-start justify-between gap-3">
        <div>
          <span
            className={`inline-block text-[11px] font-sans font-semibold uppercase tracking-wider px-2.5 py-0.5 rounded-full mb-1 ${
              isPaused ? 'bg-butter text-charcoal' : 'bg-lettuce/15 text-lettuce-ink'
            }`}
          >
            {isPaused ? 'Paused' : t.dabba.subscription.active}
          </span>
          <h3 className="font-serif text-xl font-bold text-charcoal">
            {plan
              ? `${plan.kitchen_name} · ${plan.meal_type}`
              : `${subscription.kitchen_name} · ${subscription.meal_type}`}
          </h3>
          <p className="text-xs font-sans text-charcoal/70">
            {subscription.days_per_week} days/wk
          </p>
        </div>

        <button
          type="button"
          onClick={onTogglePause}
          className="px-3.5 min-h-[44px] py-2 rounded-full border border-charcoal/25 text-xs font-sans font-semibold text-charcoal hover:bg-charcoal/10 transition-colors"
        >
          {t.dabba.subscription.pauseResume}
        </button>
      </div>

      <div className="grid grid-cols-2 gap-2 text-xs font-sans pt-2 border-t border-charcoal/10">
        <div>
          <span className="text-charcoal/60 block">{t.dabba.subscription.mealsLeft}</span>
          <span className="font-semibold text-charcoal text-sm">
            {subscription.meals_remaining}
          </span>
        </div>
        <div>
          <span className="text-charcoal/60 flex items-center gap-1">
            <CalendarClock size={12} /> {t.dabba.subscription.nextDelivery}
          </span>
          <span className="font-semibold text-charcoal">
            {dropPoint
              ? `${dropPoint.label} (${dropPoint.window_start}–${dropPoint.window_end})`
              : subscription.drop_point_id}
          </span>
        </div>
      </div>

      {!isPaused && (
        <div className="grid grid-cols-3 gap-1.5 pt-2 border-t border-charcoal/10 text-[11px] font-sans text-center">
          <div className="rounded-lg bg-lettuce/15 text-lettuce-ink font-semibold py-1.5 px-1">
            1. Subscribed
          </div>
          <div className="rounded-lg bg-butter/35 text-charcoal font-medium py-1.5 px-1">
            2. Kitchen Preps
          </div>
          <div className="rounded-lg bg-charcoal/5 text-charcoal/85 font-medium py-1.5 px-1 truncate tabular-nums">
            3. Drop {dropPoint ? dropPoint.window_start : subscription.window_start}
          </div>
        </div>
      )}
    </div>
  );
}
