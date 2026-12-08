import { useEffect, useState } from 'react';
import { Phone, X } from 'lucide-react';
import { claimIdentity, getIdentityMe } from '../../api';
import type { UIStrings } from '../../i18n';
import { usePrefsStore } from '../../store/useMealMateStore';

interface IdentityModalProps {
  open: boolean;
  sessionId: string | null;
  onClose: () => void;
  onClaimed: (toastMsg: string) => void;
  onGenericError?: (msg: string) => void;
  t: UIStrings;
}

export default function IdentityModal({
  open,
  sessionId,
  onClose,
  onClaimed,
  onGenericError,
  t,
}: IdentityModalProps) {
  const [rawDigits, setRawDigits] = useState('');
  const [displayName, setDisplayName] = useState('');
  const [inlineError, setInlineError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  if (!open) return null;

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!sessionId) return;
    setInlineError(null);
    setSubmitting(true);
    try {
      const res = await claimIdentity(sessionId, rawDigits, displayName);
      usePrefsStore.getState().setUser({
        id: res.user_id,
        phone: res.phone,
        displayName: res.display_name,
      });

      let toastMsg = t.identity.created;
      if (res.migrated_from.length > 0) {
        let creditsCount = 0;
        try {
          const me = await getIdentityMe(sessionId);
          creditsCount = me.credits?.meals_remaining ?? 0;
        } catch {
          creditsCount = 0;
        }
        toastMsg = t.identity.welcomeBack
          .replace('{name}', res.display_name || res.phone.slice(-4))
          .replace('{n}', String(creditsCount));
      }

      onClaimed(toastMsg);
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Unable to link phone number.';
      if (msg.startsWith('API 400:')) {
        try {
          const parsed = JSON.parse(msg.replace(/^API 400:\s*/, '')) as { detail?: string };
          setInlineError(parsed.detail || msg);
        } catch {
          setInlineError(msg.replace(/^API 400:\s*/, ''));
        }
      } else {
        onGenericError?.(msg);
        setInlineError(msg);
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-charcoal/70 px-4"
      role="dialog"
      aria-modal="true"
    >
      <div className="bg-cream text-charcoal rounded-2xl p-6 shadow-2xl max-w-md w-full border border-charcoal/15 relative">
        <button
          type="button"
          onClick={onClose}
          aria-label="Close"
          className="absolute top-4 right-4 text-charcoal/60 hover:text-charcoal"
        >
          <X size={18} />
        </button>

        <div className="flex items-center gap-2 mb-2">
          <div className="w-8 h-8 rounded-full bg-terracotta/15 text-terracotta flex items-center justify-center">
            <Phone size={16} />
          </div>
          <h2 className="font-serif text-2xl font-bold">{t.identity.title}</h2>
        </div>

        <p className="text-xs font-sans text-charcoal/75 mb-4">{t.identity.subtitle}</p>

        <form onSubmit={(e) => void handleSubmit(e)} className="flex flex-col gap-3">
          <div>
            <label className="block text-xs font-sans font-semibold text-charcoal mb-1">
              {t.identity.phoneLabel}
            </label>
            <div className="flex items-center rounded-xl border border-charcoal/25 bg-white focus-within:border-terracotta overflow-hidden">
              <span className="px-3 py-2.5 text-sm font-mono text-charcoal/70 bg-charcoal/5 border-r border-charcoal/15 select-none">
                +91
              </span>
              <input
                type="tel"
                inputMode="numeric"
                autoFocus
                maxLength={14}
                value={rawDigits}
                onChange={(e) => {
                  const digitsOnly = e.target.value.replace(/\D/g, '');
                  const clean =
                    digitsOnly.length > 10 && digitsOnly.startsWith('91')
                      ? digitsOnly.slice(2, 12)
                      : digitsOnly.slice(0, 10);
                  setRawDigits(clean);
                  if (inlineError) setInlineError(null);
                }}
                placeholder="9876543210"
                className="w-full px-3.5 py-2.5 bg-white text-sm font-mono text-charcoal focus:outline-none"
                required
              />
            </div>
            {inlineError && (
              <p className="text-xs font-sans text-terracotta mt-1">{inlineError}</p>
            )}
          </div>

          <div>
            <label className="block text-xs font-sans font-semibold text-charcoal mb-1">
              {t.identity.displayNameLabel}
            </label>
            <input
              type="text"
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              maxLength={40}
              className="w-full px-3.5 py-2 rounded-xl border border-charcoal/25 bg-white text-sm font-sans text-charcoal focus:outline-none focus:border-terracotta"
            />
          </div>

          <p className="text-[11px] font-sans text-charcoal/60 italic">
            {t.identity.demoNote}
          </p>

          <button
            type="submit"
            disabled={submitting || !sessionId}
            className="mt-1 w-full py-3 rounded-full bg-terracotta text-cream text-xs font-sans font-semibold uppercase tracking-widest hover:bg-chocolate transition-colors disabled:opacity-50"
          >
            {t.identity.submit}
          </button>
        </form>
      </div>
    </div>
  );
}
