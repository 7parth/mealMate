"use client";

import type { MicState } from "@/types";

interface Props {
  state: MicState;
  onPress: () => void;
  onRelease?: () => void;
  disabled?: boolean;
}

const RING_COLOUR: Record<MicState, string> = {
  idle: "ring-slate-300",
  listening: "ring-red-400 animate-pulse",
  thinking: "ring-amber-400 animate-pulse",
  speaking: "ring-emerald-400 animate-pulse",
};

const BG_COLOUR: Record<MicState, string> = {
  idle: "bg-slate-100 hover:bg-slate-200 active:bg-slate-300",
  listening: "bg-red-100",
  thinking: "bg-amber-100",
  speaking: "bg-emerald-100",
};

const LABEL: Record<MicState, string> = {
  idle: "Tap to speak",
  listening: "Listening…",
  thinking: "Thinking…",
  speaking: "Speaking…",
};

const ICON: Record<MicState, React.ReactNode> = {
  idle: (
    <svg viewBox="0 0 24 24" fill="currentColor" className="w-8 h-8 text-slate-600">
      <path d="M12 1a4 4 0 0 1 4 4v7a4 4 0 0 1-8 0V5a4 4 0 0 1 4-4z" />
      <path d="M19 11a1 1 0 0 1 2 0 9 9 0 0 1-8 8.94V22h2a1 1 0 0 1 0 2H9a1 1 0 0 1 0-2h2v-2.06A9 9 0 0 1 3 11a1 1 0 0 1 2 0 7 7 0 0 0 14 0z" />
    </svg>
  ),
  listening: (
    <svg viewBox="0 0 24 24" fill="currentColor" className="w-8 h-8 text-red-500">
      <path d="M12 1a4 4 0 0 1 4 4v7a4 4 0 0 1-8 0V5a4 4 0 0 1 4-4z" />
      <path d="M19 11a1 1 0 0 1 2 0 9 9 0 0 1-8 8.94V22h2a1 1 0 0 1 0 2H9a1 1 0 0 1 0-2h2v-2.06A9 9 0 0 1 3 11a1 1 0 0 1 2 0 7 7 0 0 0 14 0z" />
    </svg>
  ),
  thinking: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} className="w-8 h-8 text-amber-500 animate-spin">
      <path strokeLinecap="round" strokeLinejoin="round" d="M12 3v1m0 16v1M4.22 4.22l.7.7m12.16 12.16.7.7M3 12h1m16 0h1M4.92 19.08l.7-.7M18.36 5.64l.7-.7" />
    </svg>
  ),
  speaking: (
    <svg viewBox="0 0 24 24" fill="currentColor" className="w-8 h-8 text-emerald-500">
      <path d="M3 9v6h4l5 5V4L7 9H3zm13.5 3c0-1.77-1.02-3.29-2.5-4.03v8.05c1.48-.73 2.5-2.25 2.5-4.02zM14 3.23v2.06c2.89.86 5 3.54 5 6.71s-2.11 5.85-5 6.71v2.06c4.01-.91 7-4.49 7-8.77s-2.99-7.86-7-8.77z" />
    </svg>
  ),
};

export default function MicButton({ state, onPress, onRelease, disabled }: Props) {
  return (
    <div className="flex flex-col items-center gap-2">
      <button
        onPointerDown={onPress}
        onPointerUp={onRelease}
        disabled={disabled || state === "thinking"}
        aria-label={LABEL[state]}
        className={`
          w-20 h-20 rounded-full flex items-center justify-center
          ring-4 transition-all duration-200
          ${RING_COLOUR[state]} ${BG_COLOUR[state]}
          disabled:opacity-40 disabled:cursor-not-allowed
          select-none touch-none
        `}
      >
        {ICON[state]}
      </button>
      <span className="text-xs font-medium text-slate-500 tracking-wide uppercase">
        {LABEL[state]}
      </span>
    </div>
  );
}
