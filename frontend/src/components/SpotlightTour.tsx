import { useLayoutEffect, useState } from 'react';
import { createPortal } from 'react-dom';
import { X } from 'lucide-react';

export interface SpotlightStep {
  target: string;
  title: string;
  body: string;
}

interface SpotlightTourProps {
  steps: readonly SpotlightStep[];
  currentStep: number | null;
  onStepChange: (next: number) => void;
  onClose: () => void;
}

interface Rect {
  top: number;
  left: number;
  width: number;
  height: number;
  right: number;
  bottom: number;
}

export default function SpotlightTour({
  steps,
  currentStep,
  onStepChange,
  onClose,
}: SpotlightTourProps) {
  const [rect, setRect] = useState<Rect | null>(null);

  const step = currentStep !== null ? steps[currentStep] : undefined;

  useLayoutEffect(() => {
    if (!step) {
      setRect(null);
      return;
    }

    const measure = () => {
      const el = document.querySelector(`[data-tour="${step.target}"]`);
      if (!el) return;
      const r = el.getBoundingClientRect();
      setRect({
        top: r.top,
        left: r.left,
        width: r.width,
        height: r.height,
        right: r.right,
        bottom: r.bottom,
      });
    };

    const el = document.querySelector(`[data-tour="${step.target}"]`);
    el?.scrollIntoView({ behavior: 'smooth', block: 'center' });
    measure();

    const raf = requestAnimationFrame(measure);
    const t1 = setTimeout(measure, 80);
    const t2 = setTimeout(measure, 340);
    window.addEventListener('resize', measure);
    window.addEventListener('scroll', measure, true);

    return () => {
      cancelAnimationFrame(raf);
      clearTimeout(t1);
      clearTimeout(t2);
      window.removeEventListener('resize', measure);
      window.removeEventListener('scroll', measure, true);
    };
  }, [step]);

  if (currentStep === null || !step || !rect) return null;

  const pad = 8;
  const top = Math.max(0, rect.top - pad);
  const left = Math.max(0, rect.left - pad);
  const right = Math.min(window.innerWidth, rect.right + pad);
  const bottom = Math.min(window.innerHeight, rect.bottom + pad);
  const width = Math.max(0, right - left);
  const height = Math.max(0, bottom - top);

  // Even-odd polygon cutout so everything except the active control gets blurred + dimmed
  const clipPath = `polygon(
    0% 0%, 0% 100%, 100% 100%, 100% 0%, 0% 0%,
    ${left}px ${top}px,
    ${right}px ${top}px,
    ${right}px ${bottom}px,
    ${left}px ${bottom}px,
    ${left}px ${top}px
  )`;

  const cardWidth = Math.min(320, window.innerWidth - 24);
  const spaceBelow = window.innerHeight - bottom;
  const placeBelow = spaceBelow >= 195 || rect.top < 195;

  const cardLeft = Math.max(
    12,
    Math.min(left + width / 2 - cardWidth / 2, window.innerWidth - cardWidth - 12)
  );
  const caretLeft = Math.max(
    16,
    Math.min(left + width / 2 - cardLeft - 6, cardWidth - 28)
  );

  const cardStyle: React.CSSProperties = {
    position: 'fixed',
    width: cardWidth,
    left: cardLeft,
    ...(placeBelow
      ? { top: Math.min(bottom + 14, window.innerHeight - 190) }
      : { bottom: Math.min(window.innerHeight - top + 14, window.innerHeight - 190) }),
  };

  return createPortal(
    <div className="fixed inset-0 z-[60] pointer-events-none" aria-live="polite">
      {/* Blurred + shadowed backdrop with clear cutout over the target */}
      <div
        onClick={onClose}
        className="fixed inset-0 pointer-events-auto transition-all duration-300 ease-out"
        style={{
          backgroundColor: 'rgba(20, 12, 10, 0.58)',
          backdropFilter: 'blur(4px)',
          WebkitBackdropFilter: 'blur(4px)',
          clipPath,
        }}
      />

      {/* Crisp spotlight frame around the explained control */}
      <div
        className="fixed pointer-events-none rounded-2xl border-2 border-butter transition-all duration-300 ease-out"
        style={{
          top,
          left,
          width,
          height,
          boxShadow: '0 0 24px rgba(242, 208, 107, 0.35)',
        }}
      />

      {/* Explain tile anchored directly next to the target */}
      <aside
        role="dialog"
        aria-modal="true"
        aria-label={step.title}
        style={cardStyle}
        className="pointer-events-auto bg-chocolate/95 backdrop-blur-md border border-butter/70 text-cream rounded-2xl p-4 shadow-2xl transition-all duration-300 ease-out"
      >
        {/* Pointer caret */}
        <span
          aria-hidden="true"
          style={{ left: caretLeft }}
          className={`absolute w-3 h-3 bg-chocolate border-butter/70 rotate-45 ${
            placeBelow
              ? '-top-[7px] border-l border-t'
              : '-bottom-[7px] border-r border-b'
          }`}
        />

        <div className="flex items-center justify-between gap-2 mb-1">
          <span className="text-[10px] font-sans uppercase tracking-widest text-butter font-semibold">
            {currentStep + 1} / {steps.length}
          </span>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close guide"
            className="text-cream/65 hover:text-cream transition-colors"
          >
            <X size={14} />
          </button>
        </div>

        <h3 className="font-serif text-base font-bold leading-snug mb-1">
          {step.title}
        </h3>
        <p className="text-xs font-sans text-cream/85 leading-relaxed mb-3.5">
          {step.body}
        </p>

        <div className="flex items-center justify-between gap-2">
          <button
            type="button"
            onClick={onClose}
            className="text-[11px] font-sans text-cream/65 hover:text-cream underline"
          >
            Skip
          </button>
          <div className="flex items-center gap-2">
            {currentStep > 0 && (
              <button
                type="button"
                onClick={() => onStepChange(currentStep - 1)}
                className="px-3 py-1 rounded-full border border-cream/30 text-xs font-sans text-cream hover:bg-cream/10 transition-colors"
              >
                Back
              </button>
            )}
            <button
              type="button"
              onClick={() =>
                currentStep < steps.length - 1
                  ? onStepChange(currentStep + 1)
                  : onClose()
              }
              className="px-4 py-1 rounded-full bg-butter text-charcoal text-xs font-sans font-semibold hover:opacity-90 transition-opacity"
            >
              {currentStep < steps.length - 1 ? 'Next →' : 'Got it'}
            </button>
          </div>
        </div>
      </aside>
    </div>,
    document.body
  );
}
