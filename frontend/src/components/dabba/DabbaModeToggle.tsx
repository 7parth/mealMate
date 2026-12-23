import type { UIStrings } from '../../i18n';
import { usePrefsStore } from '../../store/useMealMateStore';
import type { MealMateMode } from '../../types';

interface DabbaModeToggleProps {
  mode: MealMateMode;
  liveMcpMode: boolean;
  dabbaLiveMcpSupported: boolean;
  onChangeMode: (next: MealMateMode) => void;
  onRequireIdentity?: (pending: () => void) => void;
  t: UIStrings;
}

export default function DabbaModeToggle({
  mode,
  liveMcpMode,
  dabbaLiveMcpSupported,
  onChangeMode,
  onRequireIdentity,
  t,
}: DabbaModeToggleProps) {
  const user = usePrefsStore((s) => s.user);
  const dabbaDisabled = liveMcpMode && !dabbaLiveMcpSupported;

  return (
    <div className="flex flex-wrap items-center gap-2">
      <div className="flex items-center bg-cream/10 rounded-full p-1 text-xs font-sans">
        <button
          type="button"
          onClick={() => onChangeMode('food_order')}
          className={`px-3 py-1 rounded-full transition-colors ${
            mode === 'food_order'
              ? 'bg-cream text-terracotta font-semibold'
              : 'text-cream/80 hover:text-cream'
          }`}
        >
          {t.dabba.orderFood}
        </button>
        <button
          type="button"
          disabled={dabbaDisabled}
          title={dabbaDisabled ? t.dabba.comingSoonSwiggy : t.dabba.title}
          onClick={() => {
            if (user === null && onRequireIdentity) {
              onRequireIdentity(() => onChangeMode('dabba'));
              return;
            }
            onChangeMode('dabba');
          }}
          className={`px-3 py-1 rounded-full transition-colors disabled:opacity-45 disabled:cursor-not-allowed ${
            mode === 'dabba'
              ? 'bg-butter text-charcoal font-semibold'
              : 'text-cream/80 hover:text-cream'
          }`}
        >
          {t.dabba.title}
        </button>
      </div>
      {dabbaDisabled && (
        <span className="text-[10px] font-sans px-2.5 py-1 rounded-full bg-butter/20 text-butter border border-butter/40">
          {t.dabba.comingSoonSwiggy}
        </span>
      )}
    </div>
  );
}
