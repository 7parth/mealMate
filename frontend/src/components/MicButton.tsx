interface MicButtonProps {
  isListening: boolean;
  onClick: () => void;
}

export default function MicButton({ isListening, onClick }: MicButtonProps) {
  return (
    <div className="relative flex-shrink-0">
      {/* Pulse ring – only shown while listening */}
      {isListening && (
        <span
          className="absolute inset-0 rounded-full bg-cream/30 animate-pulse-ring"
          aria-hidden="true"
        />
      )}

      <button
        type="button"
        onClick={onClick}
        aria-label={isListening ? 'Stop recording' : 'Start voice input'}
        aria-pressed={isListening}
        className={`relative z-10 w-12 h-12 rounded-full flex items-center justify-center
                    transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-butter
                    ${isListening
                      ? 'bg-cream text-terracotta'
                      : 'bg-cream/20 text-cream hover:bg-cream/30 border border-cream/40'
                    }`}
      >
        {/* Microphone SVG icon */}
        <svg
          xmlns="http://www.w3.org/2000/svg"
          viewBox="0 0 24 24"
          fill="currentColor"
          className="w-5 h-5"
          aria-hidden="true"
        >
          <path d="M12 1a4 4 0 0 1 4 4v6a4 4 0 0 1-8 0V5a4 4 0 0 1 4-4zm7 9a1 1 0 0 1 1 1 8 8 0 0 1-7 7.938V21h2a1 1 0 0 1 0 2H9a1 1 0 0 1 0-2h2v-2.062A8 8 0 0 1 4 11a1 1 0 0 1 2 0 6 6 0 0 0 12 0 1 1 0 0 1 1-1z" />
        </svg>
      </button>
    </div>
  );
}
