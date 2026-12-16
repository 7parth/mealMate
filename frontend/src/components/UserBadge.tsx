import { useState } from 'react';
import { ChevronDown, LogOut, User } from 'lucide-react';
import { logoutAuth } from '../api';
import type { UIStrings } from '../i18n';
import { usePrefsStore } from '../store/useMealMateStore';

interface UserBadgeProps {
  onSignIn?: () => void;
  onSignedOut: () => void;
  t: UIStrings;
}

export default function UserBadge({ onSignIn, onSignedOut, t }: UserBadgeProps) {
  const user = usePrefsStore((s) => s.user);
  const clearUser = usePrefsStore((s) => s.clearUser);
  const [open, setOpen] = useState(false);

  if (!user) {
    if (!onSignIn) return null;
    return (
      <button
        type="button"
        onClick={onSignIn}
        className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-cream/15 hover:bg-cream/25 text-cream text-xs font-sans font-medium transition-colors"
      >
        <User size={12} />
        <span>{t.identity.signIn}</span>
      </button>
    );
  }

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
              void logoutAuth().catch(() => {});
              clearUser();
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
