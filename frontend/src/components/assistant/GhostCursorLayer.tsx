/**
 * GhostCursorLayer — Compositor-friendly AI DOM Choreography Layer.
 *
 * Implements Agentic UX visual intent signaling:
 *  - Smooth GPU `translate3d` glide to `[data-agent-target="..."]`
 *  - WAAPI micro-press click animation (`element.animate`)
 *  - `prefers-reduced-motion` + `aria-hidden="true"` compliance
 */

export interface GhostCursorState {
  visible: boolean;
  x: number;
  y: number;
  clicking: boolean;
  label: string;
}

export interface ChoreographyAction {
  id: string;
  label: string;
  targetId?: string;
  fallbackTargetId?: string;
  onCommit?: () => void | Promise<void>;
  dwellMs?: number;
}

export function prefersReducedMotion(): boolean {
  if (typeof window === 'undefined' || !window.matchMedia) return false;
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

export function findAgentTarget(
  targetId?: string,
  fallbackTargetId?: string
): { el: HTMLElement; resolvedId: string } | null {
  if (typeof document === 'undefined') return null;
  if (targetId) {
    const el = document.querySelector<HTMLElement>(`[data-agent-target="${targetId}"]`);
    if (el) return { el, resolvedId: targetId };
  }
  if (fallbackTargetId) {
    const el = document.querySelector<HTMLElement>(`[data-agent-target="${fallbackTargetId}"]`);
    if (el) return { el, resolvedId: fallbackTargetId };
  }
  return null;
}

export function pulseTargetElement(el: HTMLElement): void {
  if (prefersReducedMotion() || typeof el.animate !== 'function') return;
  try {
    el.animate(
      [
        { transform: 'scale(1)', boxShadow: '0 0 0 0 rgba(244, 211, 94, 0)' },
        { transform: 'scale(0.95)', boxShadow: '0 0 0 6px rgba(244, 211, 94, 0.55)' },
        { transform: 'scale(1.03)', boxShadow: '0 0 0 10px rgba(244, 211, 94, 0)' },
        { transform: 'scale(1)', boxShadow: '0 0 0 0 rgba(244, 211, 94, 0)' },
      ],
      { duration: 360, easing: 'cubic-bezier(0.22, 1, 0.36, 1)' }
    );
  } catch {
    // Ignore Web Animations unsupported environments
  }
}

export function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => window.setTimeout(resolve, ms));
}

export default function GhostCursorLayer({ cursor }: { cursor: GhostCursorState }) {
  if (!cursor.visible) return null;

  return (
    <div
      aria-hidden="true"
      style={{
        transform: `translate3d(${Math.round(cursor.x)}px, ${Math.round(cursor.y)}px, 0)`,
        transition: 'transform 420ms cubic-bezier(0.22, 1, 0.36, 1), opacity 180ms ease',
      }}
      className="fixed top-0 left-0 z-[80] pointer-events-none select-none flex items-start gap-1.5"
    >
      <div className="relative -translate-x-1 -translate-y-1">
        {cursor.clicking && (
          <span className="absolute -inset-2 rounded-full border-2 border-butter animate-ping" />
        )}
        <svg
          className={`w-6 h-6 text-butter drop-shadow-[0_3px_8px_rgba(0,0,0,0.55)] transition-transform duration-150 ${
            cursor.clicking ? 'scale-90' : 'scale-100'
          }`}
          viewBox="0 0 24 24"
          fill="currentColor"
        >
          <path
            d="M4.5 2.75L19.5 11.2L12.7 13.4L9.8 20.3L4.5 2.75Z"
            stroke="#2B1810"
            strokeWidth="1.6"
            strokeLinejoin="round"
          />
        </svg>
      </div>

      {cursor.label && (
        <div className="mt-4 px-2.5 py-1 rounded-full bg-charcoal/95 text-cream border border-butter/70 text-[11px] font-sans font-semibold shadow-xl whitespace-nowrap backdrop-blur-sm">
          {cursor.label}
        </div>
      )}
    </div>
  );
}
