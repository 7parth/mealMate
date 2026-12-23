import { useLayoutEffect, useRef, type ReactNode } from 'react';
import {
  CheckCircle2,
  Eye,
  Loader2,
  Mic,
  Minimize2,
  Settings,
  Sparkles,
  Square,
  X,
  Zap,
} from 'lucide-react';
import type { UIStrings } from '../../i18n';
import type { AgentActionStep } from '../../types';
import { prefersReducedMotion } from './GhostCursorLayer';

type VoiceState = 'idle' | 'listening' | 'thinking' | 'speaking';

interface MorphingAssistantBubbleProps {
  expanded: boolean;
  onExpand: () => void;
  onDock: () => void;
  voiceState: VoiceState;
  alwaysOnMic: boolean;
  onMicPress: () => void;
  onStopControl: () => void;
  showActionFlow: boolean;
  onToggleShowActionFlow: () => void;
  settingsOpen: boolean;
  onToggleSettings: () => void;
  flowSteps: AgentActionStep[];
  cornerMessage: string | null;
  onDismissFlow: () => void;
  micIcon: ReactNode;
  micClass: string;
  micLabel: string;
  t: UIStrings;
  children: ReactNode;
}

export default function MorphingAssistantBubble({
  expanded,
  onExpand,
  onDock,
  voiceState,
  alwaysOnMic,
  onMicPress,
  onStopControl,
  showActionFlow,
  onToggleShowActionFlow,
  settingsOpen,
  onToggleSettings,
  flowSteps,
  cornerMessage,
  onDismissFlow,
  micIcon: _micIcon,
  micClass,
  micLabel,
  t,
  children,
}: MorphingAssistantBubbleProps) {
  const dockRef = useRef<HTMLDivElement | null>(null);
  const modalRef = useRef<HTMLDivElement | null>(null);
  const lastDockRectRef = useRef<DOMRect | null>(null);

  const handleExpandClick = () => {
    if (dockRef.current) {
      lastDockRectRef.current = dockRef.current.getBoundingClientRect();
    }
    onExpand();
  };

  useLayoutEffect(() => {
    if (!expanded || !modalRef.current || prefersReducedMotion()) return;
    const modal = modalRef.current;
    const targetRect = modal.getBoundingClientRect();
    const origin = lastDockRectRef.current;
    if (!origin || typeof modal.animate !== 'function') return;

    const dx = origin.left + origin.width / 2 - (targetRect.left + targetRect.width / 2);
    const dy = origin.top + origin.height / 2 - (targetRect.top + targetRect.height / 2);
    const sx = Math.max(0.2, origin.width / Math.max(1, targetRect.width));
    const sy = Math.max(0.15, origin.height / Math.max(1, targetRect.height));

    try {
      modal.animate(
        [
          {
            transform: `translate3d(${dx}px, ${dy}px, 0) scale(${sx}, ${sy})`,
            opacity: 0.45,
          },
          {
            transform: 'translate3d(0, 0, 0) scale(1, 1)',
            opacity: 1,
          },
        ],
        {
          duration: 300,
          easing: 'cubic-bezier(0.22, 1, 0.36, 1)',
        }
      );
    } catch {
      // Fallback: no-op
    }
  }, [expanded]);

  const anyActiveStep = flowSteps.some((s) => s.status === 'active');
  const showCornerPopup = flowSteps.length > 0 || Boolean(cornerMessage);

  return (
    <>
      {/* ── Zero-Scroll Centered Voice Orb Stage ─────────────────────────────── */}
      {expanded && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-6 bg-charcoal/70 backdrop-blur-md"
          role="dialog"
          aria-modal="true"
          aria-label={t.aiBubble.openAssistant}
          onClick={(e) => {
            if (e.target === e.currentTarget) onDock();
          }}
        >
          <div
            ref={modalRef}
            className="w-full max-w-xl max-h-[92dvh] overflow-y-auto rounded-3xl bg-gradient-to-b from-chocolate via-terracotta/95 to-chocolate text-cream border border-cream/25 shadow-[0_28px_80px_rgba(20,12,8,0.6)] p-4 sm:p-6 flex flex-col gap-4"
          >
            {/* Minimal Header: Title + Flow Toggle + Settings Gear + Dock */}
            <div className="flex items-center justify-between gap-2 pb-2 border-b border-cream/15">
              <div className="flex items-center gap-2">
                <div className="w-8 h-8 rounded-full bg-butter text-charcoal flex items-center justify-center shadow">
                  <Sparkles size={16} />
                </div>
                <div>
                  <h2 className="font-serif text-lg font-bold leading-none">Mealmate AI</h2>
                  <p className="text-[10px] font-sans text-cream/70 mt-0.5">
                    {showActionFlow ? t.aiBubble.flowOnHint : t.aiBubble.flowOffHint}
                  </p>
                </div>
              </div>

              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  role="switch"
                  aria-checked={showActionFlow}
                  onClick={onToggleShowActionFlow}
                  className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-sans font-semibold border transition-colors ${
                    showActionFlow
                      ? 'bg-butter text-charcoal border-butter'
                      : 'bg-cream/10 text-cream border-cream/30 hover:bg-cream/20'
                  }`}
                >
                  {showActionFlow ? <Eye size={12} /> : <Zap size={12} />}
                  <span className="hidden sm:inline">
                    {showActionFlow ? t.aiBubble.flowOn : t.aiBubble.flowOff}
                  </span>
                </button>

                <button
                  type="button"
                  data-tour="ai-settings"
                  onClick={onToggleSettings}
                  aria-label="Assistant settings"
                  aria-pressed={settingsOpen}
                  className={`w-8 h-8 rounded-full flex items-center justify-center transition-colors ${
                    settingsOpen
                      ? 'bg-cream text-terracotta'
                      : 'bg-cream/15 hover:bg-cream/25 text-cream'
                  }`}
                >
                  <Settings size={14} />
                </button>

                <button
                  type="button"
                  onClick={onDock}
                  aria-label={t.aiBubble.dockCorner}
                  title={t.aiBubble.dockCorner}
                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-cream/15 hover:bg-cream/25 text-xs font-sans text-cream transition-colors"
                >
                  <Minimize2 size={13} />
                  <span className="hidden sm:inline">{t.aiBubble.dockCorner}</span>
                </button>
              </div>
            </div>

            {children}
          </div>
        </div>
      )}

      {/* ── Corner Docked AI Assistant + Auto-Pop Action Card ─────────────────── */}
      {!expanded && (
        <div
          ref={dockRef}
          className="fixed bottom-[calc(4.75rem+env(safe-area-inset-bottom))] md:bottom-6 right-3 sm:right-6 z-[55] flex flex-col items-end gap-2.5 max-w-[calc(100vw-1.5rem)]"
        >
          {showCornerPopup && (
            <div
              role="status"
              aria-live="polite"
              className="bg-charcoal/95 text-cream border border-butter/60 rounded-2xl px-4 py-3 shadow-2xl backdrop-blur-md flex flex-col gap-2 min-w-0 w-[min(20rem,calc(100vw-1.5rem))]"
            >
              <div className="flex items-center justify-between gap-2 text-[10px] font-sans uppercase tracking-wider text-butter font-semibold">
                <span className="inline-flex items-center gap-1.5">
                  {anyActiveStep || voiceState === 'thinking' ? (
                    <Loader2 size={11} className="animate-spin" />
                  ) : (
                    <CheckCircle2 size={11} className="text-lettuce" />
                  )}
                  {anyActiveStep || voiceState === 'thinking'
                    ? 'AI working on menu...'
                    : t.aiBubble.dockedDone}
                </span>
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    onClick={onToggleShowActionFlow}
                    className="px-1.5 py-0.5 rounded bg-cream/10 hover:bg-cream/20 text-[9px] text-cream/90"
                  >
                    {showActionFlow ? t.aiBubble.flowOn : t.aiBubble.flowOff}
                  </button>
                  <button
                    type="button"
                    onClick={onDismissFlow}
                    aria-label="Dismiss"
                    className="text-cream/60 hover:text-cream"
                  >
                    <X size={12} />
                  </button>
                </div>
              </div>

              {flowSteps.length > 0 && (
                <div className="flex flex-col gap-1">
                  {flowSteps.map((step) => (
                    <div
                      key={step.id}
                      className={`flex items-center gap-2 text-xs font-sans ${
                        step.status === 'active'
                          ? 'text-butter font-semibold'
                          : step.status === 'done'
                          ? 'text-cream/85'
                          : 'text-cream/45'
                      }`}
                    >
                      <span
                        className={`w-2 h-2 rounded-full flex-shrink-0 ${
                          step.status === 'active'
                            ? 'bg-butter animate-pulse'
                            : step.status === 'done'
                            ? 'bg-lettuce'
                            : 'bg-cream/30'
                        }`}
                      />
                      <span className="truncate">{step.label}</span>
                    </div>
                  ))}
                </div>
              )}

              {cornerMessage && (
                <p className="text-xs font-sans text-cream/90 leading-relaxed line-clamp-3 border-t border-cream/10 pt-1.5">
                  {cornerMessage}
                </p>
              )}
            </div>
          )}

          {/* Compact Corner Floating Bubble Controls */}
          <div className="flex items-center gap-1.5 bg-charcoal/95 border border-butter/55 rounded-full p-1.5 shadow-[0_14px_36px_rgba(20,12,8,0.5)] backdrop-blur-md">
            <button
              type="button"
              onClick={voiceState !== 'idle' ? onStopControl : onMicPress}
              aria-label={voiceState !== 'idle' ? t.stop : micLabel}
              className={`relative w-10 h-10 rounded-full flex items-center justify-center transition-all ${
                voiceState === 'idle'
                  ? 'bg-cream/15 text-cream hover:bg-butter hover:text-charcoal'
                  : voiceState === 'listening'
                  ? 'bg-butter text-charcoal ring-2 ring-butter/50'
                  : micClass
              }`}
            >
              {voiceState === 'listening' && (
                <span
                  aria-hidden="true"
                  className="absolute -top-0.5 -right-0.5 w-2.5 h-2.5 rounded-full bg-tomato border border-charcoal animate-pulse"
                />
              )}
              {voiceState === 'speaking' || voiceState === 'thinking' ? (
                <Square size={14} fill="currentColor" />
              ) : voiceState === 'listening' ? (
                <Square size={13} fill="currentColor" />
              ) : (
                <Mic size={16} />
              )}
            </button>

            <button
              type="button"
              data-agent-target="ai-corner-dock"
              data-tour="ai-dock"
              onClick={handleExpandClick}
              aria-label={t.aiBubble.openAssistant}
              className="inline-flex items-center gap-2 pl-2.5 pr-4 py-2 rounded-full bg-butter text-charcoal font-sans text-xs font-bold uppercase tracking-wider hover:opacity-95 transition-opacity"
            >
              <Sparkles size={14} />
              <span>
                {voiceState === 'listening'
                  ? 'Listening'
                  : voiceState === 'thinking'
                  ? 'Thinking'
                  : voiceState === 'speaking'
                  ? 'Speaking'
                  : t.aiBubble.askAi}
              </span>
              {alwaysOnMic && (
                <span className="w-2 h-2 rounded-full bg-tomato animate-pulse" />
              )}
            </button>
          </div>
        </div>
      )}
    </>
  );
}
