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
    <div className="relative flex items-center justify-center my-2 select-none">
      {/* Outer ambient halo */}
      <div
        aria-hidden="true"
        className={`absolute w-40 h-40 rounded-full blur-2xl transition-all duration-500 motion-reduce:transition-none ${
          isListening
            ? 'bg-butter/40 scale-110'
            : isThinking
            ? 'bg-cream/30 scale-105'
            : isSpeaking
            ? 'bg-lettuce/40 scale-115'
            : 'bg-butter/20 scale-95'
        }`}
      />

      {/* Concentric ripple rings for listening / speaking */}
      {(isListening || isSpeaking) && (
        <>
          <span
            aria-hidden="true"
            className={`absolute w-32 h-32 rounded-full border-2 animate-ping motion-reduce:animate-none ${
              isSpeaking ? 'border-lettuce/50' : 'border-butter/60'
            }`}
          />
          <span
            aria-hidden="true"
            className="absolute w-36 h-36 rounded-full border border-cream/25 animate-pulse motion-reduce:animate-none"
          />
        </>
      )}

      {/* Swirling gradient ring for thinking */}
      {isThinking && (
        <span
          aria-hidden="true"
          className="absolute w-32 h-32 rounded-full p-[3px] animate-spin motion-reduce:animate-none"
          style={{
            background:
              'conic-gradient(from 0deg, rgba(233,185,73,0.95), rgba(245,240,223,0.2), rgba(99,125,69,0.85), rgba(233,185,73,0.95))',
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
        className={`relative z-10 w-28 h-28 rounded-full flex flex-col items-center justify-center gap-1.5 shadow-[0_16px_48px_rgba(33,26,21,0.45)] border transition-all duration-300 motion-reduce:transition-none ${
          isListening
            ? 'bg-gradient-to-br from-butter via-ivory to-butter/80 text-charcoal border-white/80 scale-105'
            : isThinking
            ? 'bg-gradient-to-br from-chocolate to-charcoal text-butter border-butter/50 scale-95'
            : isSpeaking
            ? 'bg-gradient-to-br from-lettuce via-lettuce-ink to-chocolate text-cream border-cream/50 scale-105'
            : 'bg-gradient-to-br from-butter/90 via-cream to-butter/70 text-charcoal border-white/70 hover:scale-105'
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
        ) : isThinking ? (
          <Square size={22} fill="currentColor" />
        ) : (
          <Mic size={28} />
        )}
        <span className="text-[10px] font-sans font-bold uppercase tracking-widest opacity-80">
          {isListening
            ? 'Listening'
            : isThinking
            ? 'Stop'
            : isSpeaking
            ? 'Speaking'
            : 'Tap Mic'}
        </span>
      </button>
    </div>
  );
}
