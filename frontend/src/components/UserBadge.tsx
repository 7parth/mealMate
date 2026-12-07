import { useState } from 'react';
import { ChevronDown, LogOut, User } from 'lucide-react';
import type { UIStrings } from '../i18n';
import { usePrefsStore } from '../store/useMealMateStore';

interface UserBadgeProps {
  onSignedOut: () => void;
  t: UIStrings;
}

export default function UserBadge({ onSignedOut, t }: UserBadgeProps) {
  const user = usePrefsStore((s) => s.user);
  const clearUser = usePrefsStore((s) => s.clearUser);
  const setDabbaState = usePrefsStore((s) => s.setDabbaState);
  const [open, setOpen] = useState(false);

  if (!user) return null;

  const last4 = user.phone.slice(-4);
  const label = user.displayName ? `${user.displayName} · ${last4}` : `•••${last4}`;

  return (
    <div className="relative">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-cream/15 hover:bg-cream/25 text-cream text-xs font-sans transition-colors"
      >
        <User size={12} />
        <span>{label}</span>
        <ChevronDown size={12} />
      </button>

      {open && (
        <div className="absolute right-0 mt-1.5 w-40 rounded-xl bg-cream text-charcoal shadow-xl border border-charcoal/15 py-1 z-40">
          <button
            type="button"
            onClick={() => {
              setOpen(false);
              clearUser();
              setDabbaState({
                selectedPlanId: null,
                subscriptionId: null,
                creditsBalancePaise: 0,
                mealsRemaining: 0,
                dropPointId: null,
                squadId: null,
              });
              onSignedOut();
            }}
            className="w-full px-3 py-2 text-left text-xs font-sans font-semibold text-terracotta hover:bg-charcoal/5 flex items-center gap-2"
          >
            <LogOut size={12} />
            <span>{t.identity.signOut}</span>
          </button>
        </div>
      )}
    </div>
  );
}
