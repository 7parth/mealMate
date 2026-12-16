import { useEffect, useState } from 'react';
import { ArrowLeft, KeyRound, Phone, Sparkles, X } from 'lucide-react';
import { getDabbaCredits, requestOtp, verifyOtp } from '../../api';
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

function parseApiError(err: unknown, fallback: string): { isValidation: boolean; message: string } {
  const raw = err instanceof Error ? err.message : fallback;
  if (raw.startsWith('API 400:') || raw.startsWith('API 401:')) {
    const stripped = raw.replace(/^API 40[01]:\s*/, '');
    try {
      const parsed = JSON.parse(stripped) as { detail?: string };
      return { isValidation: true, message: parsed.detail || stripped };
    } catch {
      return { isValidation: true, message: stripped };
    }
  }
  return { isValidation: false, message: raw };
}

export default function IdentityModal({
  open,
  sessionId,
  onClose,
  onClaimed,
  onGenericError,
  t,
}: IdentityModalProps) {
  const [step, setStep] = useState<'phone' | 'otp'>('phone');
  const [rawDigits, setRawDigits] = useState('');
  const [displayName, setDisplayName] = useState('');
  const [challengeId, setChallengeId] = useState<string | null>(null);
  const [confirmedPhone, setConfirmedPhone] = useState('');
  const [otpCode, setOtpCode] = useState('');
  const [demoOtp, setDemoOtp] = useState<string | null>(null);
  const [inlineError, setInlineError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!open) {
      setStep('phone');
      setChallengeId(null);
      setOtpCode('');
      setDemoOtp(null);
      setInlineError(null);
      return;
    }
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  if (!open) return null;

  async function sendOtpRequest() {
    setInlineError(null);
    setSubmitting(true);
    try {
      const res = await requestOtp(rawDigits);
      setChallengeId(res.challenge_id);
      setConfirmedPhone(res.phone);
      setDemoOtp(res.demo_otp ?? null);
      setOtpCode('');
      setStep('otp');
    } catch (err) {
      const parsed = parseApiError(err, 'Unable to send OTP.');
      if (!parsed.isValidation) onGenericError?.(parsed.message);
      setInlineError(parsed.message);
    } finally {
      setSubmitting(false);
    }
  }

  async function handlePhoneSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!sessionId) return;
    await sendOtpRequest();
  }

  async function handleOtpSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!sessionId || !challengeId) return;
    setInlineError(null);
    setSubmitting(true);
    try {
      const res = await verifyOtp({
        challenge_id: challengeId,
        phone: confirmedPhone || rawDigits,
        code: otpCode.trim(),
        session_id: sessionId,
        display_name: displayName,
      });

      const store = usePrefsStore.getState();
      store.setAuthToken(res.access_token);
      store.setUser({
        id: res.user.id,
        phone: res.user.phone,
        displayName: res.user.display_name,
      });
      if (res.preferences && typeof res.preferences === 'object') {
        store.hydratePreferences(res.preferences);
      }

      let toastMsg = t.identity.created;
      if (res.migrated_from.length > 0) {
        let creditsCount = 0;
        try {
          const cred = await getDabbaCredits(sessionId);
          creditsCount = cred.meals_remaining ?? 0;
        } catch {
          creditsCount = 0;
        }
        toastMsg = t.identity.welcomeBack
          .replace('{name}', res.user.display_name || res.user.phone.slice(-4))
          .replace('{n}', String(creditsCount));
      }

      onClaimed(toastMsg);
    } catch (err) {
      const parsed = parseApiError(err, 'Unable to verify OTP.');
      if (!parsed.isValidation) onGenericError?.(parsed.message);
      setInlineError(parsed.message);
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
            {step === 'phone' ? <Phone size={16} /> : <KeyRound size={16} />}
          </div>
          <h2 className="font-serif text-2xl font-bold">{t.identity.title}</h2>
        </div>

        <p className="text-xs font-sans text-charcoal/75 mb-4">{t.identity.subtitle}</p>

        {step === 'phone' ? (
          <form onSubmit={(e) => void handlePhoneSubmit(e)} className="flex flex-col gap-3">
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

            <button
              type="submit"
              disabled={submitting || !sessionId || rawDigits.length < 10}
              className="mt-1 w-full py-3 rounded-full bg-terracotta text-cream text-xs font-sans font-semibold uppercase tracking-widest hover:bg-chocolate transition-colors disabled:opacity-50"
            >
              {t.identity.sendOtp}
            </button>
          </form>
        ) : (
          <form onSubmit={(e) => void handleOtpSubmit(e)} className="flex flex-col gap-3">
            <div className="flex items-center justify-between text-xs font-sans bg-charcoal/5 px-3 py-2 rounded-xl">
              <span className="font-mono font-semibold text-charcoal">
                {confirmedPhone || `+91${rawDigits}`}
              </span>
              <button
                type="button"
                onClick={() => {
                  setStep('phone');
                  setOtpCode('');
                  setDemoOtp(null);
                  setInlineError(null);
                }}
                className="inline-flex items-center gap-1 text-terracotta font-semibold hover:underline"
              >
                <ArrowLeft size={12} />
                <span>{t.identity.changeNumber}</span>
              </button>
            </div>

            {demoOtp && (
              <button
                type="button"
                onClick={() => {
                  setOtpCode(demoOtp);
                  setInlineError(null);
                }}
                className="flex items-center justify-between gap-2 px-3 py-2 rounded-xl bg-butter/25 border border-butter/60 text-left text-xs font-sans text-charcoal hover:bg-butter/35 transition-colors"
              >
                <span className="inline-flex items-center gap-1.5 font-medium">
                  <Sparkles size={13} className="text-terracotta shrink-0" />
                  <span>{t.identity.demoOtpHint.replace('{otp}', demoOtp)}</span>
                </span>
              </button>
            )}

            <div>
              <label className="block text-xs font-sans font-semibold text-charcoal mb-1">
                {t.identity.otpLabel}
              </label>
              <input
                type="text"
                inputMode="numeric"
                autoFocus
                maxLength={6}
                value={otpCode}
                onChange={(e) => {
                  setOtpCode(e.target.value.replace(/\D/g, '').slice(0, 6));
                  if (inlineError) setInlineError(null);
                }}
                placeholder={t.identity.otpPlaceholder}
                className="w-full px-3.5 py-2.5 rounded-xl border border-charcoal/25 bg-white text-base tracking-[0.3em] text-center font-mono text-charcoal focus:outline-none focus:border-terracotta"
                required
              />
              {inlineError && (
                <p className="text-xs font-sans text-terracotta mt-1">{inlineError}</p>
              )}
            </div>

            <button
              type="submit"
              disabled={submitting || !sessionId || !challengeId || otpCode.length !== 6}
              className="mt-1 w-full py-3 rounded-full bg-terracotta text-cream text-xs font-sans font-semibold uppercase tracking-widest hover:bg-chocolate transition-colors disabled:opacity-50"
            >
              {t.identity.verifyOtp}
            </button>

            <button
              type="button"
              disabled={submitting}
              onClick={() => void sendOtpRequest()}
              className="text-xs font-sans font-semibold text-charcoal/70 hover:text-terracotta self-center py-1 disabled:opacity-50"
            >
              {t.identity.resendOtp}
            </button>
          </form>
        )}
      </div>
    </div>
  );
}
