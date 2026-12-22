import { Wallet } from 'lucide-react';
import type { UIStrings } from '../../i18n';

interface DabbaCreditsWidgetProps {
  balancePaise: number;
  mealsRemaining: number;
  onTopUp: () => void;
  loading?: boolean;
  t: UIStrings;
}

export default function DabbaCreditsWidget({
  balancePaise,
  mealsRemaining,
  onTopUp,
  loading = false,
  t,
}: DabbaCreditsWidgetProps) {
  const balanceRupees = Math.round(balancePaise / 100);

  return (
    <div className="bg-cream text-charcoal rounded-2xl p-5 shadow-lg border border-charcoal/10 flex flex-wrap items-center justify-between gap-3">
      <div className="flex items-center gap-3">
        <div className="w-10 h-10 rounded-full bg-butter/30 text-charcoal flex items-center justify-center">
          <Wallet size={18} />
        </div>
        <div>
          <p className="text-[11px] font-sans uppercase tracking-widest text-charcoal/65">
            {t.dabba.credits.balance} · Demo Placeholder
          </p>
          <p className="font-serif text-2xl font-bold text-charcoal leading-tight tabular-nums">
            ₹{balanceRupees}
            <span className="text-xs font-sans font-normal text-charcoal/70 ml-2">
              ({mealsRemaining} {t.dabba.subscription.mealsLeft})
            </span>
          </p>
        </div>
      </div>

      <button
        type="button"
        disabled={loading}
        onClick={onTopUp}
        className="px-4 min-h-[44px] py-2 rounded-full bg-terracotta text-cream text-xs font-sans font-semibold hover:bg-terracotta/90 transition-colors disabled:opacity-50"
      >
        {t.dabba.credits.topUp}
      </button>
    </div>
  );
}
