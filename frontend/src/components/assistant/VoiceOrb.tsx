import { Mic, Square } from 'lucide-react';

type VoiceState = 'idle' | 'listening' | 'thinking' | 'speaking';

interface VoiceOrbProps {
  voiceState: VoiceState;
  alwaysOnMic: boolean;
  onPress: () => void;
  onStop: () => void;
  ariaLabel: string;
}

export default function VoiceOrb({
  voiceState,
  alwaysOnMic,
  onPress,
  onStop,
  ariaLabel,
}: VoiceOrbProps) {
  const isListening = voiceState === 'listening';
  const isThinking = voiceState === 'thinking';
  const isSpeaking = voiceState === 'speaking';

  return (
    <div className="relative flex flex-col items-center justify-center gap-3 py-1 select-none">
      <div className="relative flex items-center justify-center w-36 h-36">
        {/* Soft ambient halo */}
        <div
          aria-hidden="true"
          className={`absolute inset-0 rounded-full blur-2xl transition-all duration-500 motion-reduce:transition-none ${
            isListening
              ? 'bg-butter/45 scale-105'
              : isThinking
              ? 'bg-cream/25 scale-100'
              : isSpeaking
              ? 'bg-lettuce/45 scale-110'
              : 'bg-butter/20 scale-90'
          }`}
        />

        {/* Subtle breathing ring for listening / speaking (no jarring ping) */}
        {(isListening || isSpeaking) && (
          <span
            aria-hidden="true"
            className={`absolute inset-2 rounded-full border-2 animate-pulse motion-reduce:animate-none ${
              isSpeaking ? 'border-lettuce/70' : 'border-butter/75'
            }`}
          />
        )}

        {/* Swirling gradient ring for thinking */}
        {isThinking && (
          <span
            aria-hidden="true"
            className="absolute inset-3 rounded-full p-[3px] animate-spin motion-reduce:animate-none"
            style={{
              background:
                'conic-gradient(from 0deg, rgba(233,185,73,0.95), rgba(245,240,223,0.15), rgba(99,125,69,0.85), rgba(233,185,73,0.95))',
            }}
          >
            <span className="block w-full h-full rounded-full bg-chocolate" />
          </span>
        )}

        {/* Core interactive orb */}
        <button
          type="button"
          data-tour="mic"
          onClick={isSpeaking || isThinking ? onStop : onPress}
          aria-label={ariaLabel}
          aria-pressed={alwaysOnMic}
          className={`relative z-10 w-24 h-24 rounded-full flex items-center justify-center shadow-[0_14px_40px_rgba(20,12,8,0.5)] border-2 transition-all duration-300 motion-reduce:transition-none focus:outline-none focus-visible:ring-2 focus-visible:ring-butter ${
            isListening
              ? 'bg-gradient-to-br from-butter via-ivory to-butter/85 text-charcoal border-white/90 scale-105'
              : isThinking
              ? 'bg-gradient-to-br from-chocolate to-charcoal text-butter border-butter/60 scale-95'
              : isSpeaking
              ? 'bg-gradient-to-br from-lettuce via-lettuce-ink to-chocolate text-cream border-cream/60 scale-105'
              : 'bg-gradient-to-br from-butter/95 via-cream to-butter/75 text-charcoal border-white/75 hover:scale-105 active:scale-95'
          }`}
        >
          {isSpeaking ? (
            <div className="flex items-end gap-1 h-7" aria-hidden="true">
              <span className="w-1.5 bg-cream rounded-full animate-bounce h-4 [animation-delay:0ms]" />
              <span className="w-1.5 bg-cream rounded-full animate-bounce h-7 [animation-delay:120ms]" />
              <span className="w-1.5 bg-cream rounded-full animate-bounce h-5 [animation-delay:240ms]" />
              <span className="w-1.5 bg-cream rounded-full animate-bounce h-7 [animation-delay:90ms]" />
              <span className="w-1.5 bg-cream rounded-full animate-bounce h-3 [animation-delay:200ms]" />
            </div>
          ) : isListening ? (
            <div className="flex items-center gap-1 h-7" aria-hidden="true">
              <span className="w-1 bg-charcoal/85 rounded-full animate-pulse h-3 [animation-delay:0ms]" />
              <span className="w-1 bg-charcoal rounded-full animate-pulse h-6 [animation-delay:120ms]" />
              <span className="w-1 bg-charcoal rounded-full animate-pulse h-7 [animation-delay:220ms]" />
              <span className="w-1 bg-charcoal rounded-full animate-pulse h-5 [animation-delay:80ms]" />
              <span className="w-1 bg-charcoal/85 rounded-full animate-pulse h-3 [animation-delay:180ms]" />
            </div>
          ) : isThinking ? (
            <Square size={20} fill="currentColor" />
          ) : (
            <Mic size={28} strokeWidth={2.2} />
          )}
        </button>
      </div>

      {/* Crisp state label outside the orb */}
      <span
        className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-[11px] font-sans font-semibold tracking-wide border ${
          isListening
            ? 'bg-butter/20 text-butter border-butter/50'
            : isThinking
            ? 'bg-cream/10 text-cream/85 border-cream/25'
            : isSpeaking
            ? 'bg-lettuce/25 text-cream border-lettuce/60'
            : 'bg-cream/10 text-cream/80 border-cream/20'
        }`}
      >
        {isListening && (
          <span className="w-1.5 h-1.5 rounded-full bg-butter animate-pulse" />
        )}
        {isListening
          ? alwaysOnMic
            ? 'Listening · Hands-free (tap to stop)'
            : 'Listening · Tap to stop'
          : isThinking
          ? 'Thinking · Tap to cancel'
          : isSpeaking
          ? 'Speaking · Tap to interrupt'
          : 'Tap mic to speak'}
      </span>
    </div>
  );
}
