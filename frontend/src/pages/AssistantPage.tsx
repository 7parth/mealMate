import { useState, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { Mic, MicOff, Send, ArrowLeft } from 'lucide-react';
import ComparisonCard from '../components/ComparisonCard';

const SUGGESTION_CHIPS = [
  'मला ₹२०० रुपयांमध्ये व्हेज बिर्याणी हवी आहे',
  'मुझे 150 के अंदर पनीर चाहिए',
  'Veg biryani under ₹200',
  'Dinner for two, vegetarian, under ₹400',
];

type ResultState = 'idle' | 'searching' | 'found';

export default function AssistantPage() {
  const navigate = useNavigate();
  const inputRef = useRef<HTMLInputElement>(null);

  const [inputValue, setInputValue] = useState('');
  const [isListening, setIsListening] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [selectedChip, setSelectedChip] = useState<string | null>(null);
  const [result, setResult] = useState<ResultState>('idle');
  const [orderReady, setOrderReady] = useState(false);
  const [recognition, setRecognition] = useState<SpeechRecognition | null>(null);

  function toggleMic() {
    if (isListening) {
      recognition?.stop();
      setIsListening(false);
      return;
    }

    const SR = window.SpeechRecognition ?? (window as unknown as { webkitSpeechRecognition?: typeof SpeechRecognition }).webkitSpeechRecognition;
    if (!SR) {
      setIsListening(true);
      setTimeout(() => {
        setInputValue('Veg biryani under ₹200');
        setIsListening(false);
      }, 900);
      return;
    }

    const r = new SR();
    r.lang = 'en-IN';
    r.interimResults = true;
    r.continuous = false;

    r.onresult = (e: SpeechRecognitionEvent) => {
      const transcript = Array.from(e.results)
        .map((res) => res[0].transcript)
        .join('');
      setInputValue(transcript);
    };
    r.onend = () => setIsListening(false);
    r.onerror = () => setIsListening(false);

    r.start();
    setRecognition(r);
    setIsListening(true);
  }

  function handleChipClick(chip: string) {
    setSelectedChip(chip);
    setInputValue(chip);
    inputRef.current?.focus();
  }

  async function handleSubmit(e?: React.FormEvent) {
    e?.preventDefault();
    if (!inputValue.trim() || isSubmitting) return;

    setIsSubmitting(true);
    setOrderReady(false);
    setResult('searching');

    try {
      await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: inputValue, language: 'en', sessionId: 'demo' }),
      });
    } catch {
      // Stub backend fallback
    }

    setResult('found');
    setIsSubmitting(false);
  }

  return (
    <div className="min-h-screen bg-terracotta text-cream flex flex-col">
      <header className="flex items-center justify-between px-6 md:px-10 py-5 border-b border-cream/10">
        <a
          href="/"
          onClick={(e) => {
            e.preventDefault();
            navigate('/');
          }}
          className="flex items-baseline gap-0 text-cream"
        >
          <span className="font-serif text-2xl font-bold leading-none">Meal</span>
          <span className="font-serif text-2xl font-normal italic leading-none">mate</span>
        </a>

        <div className="flex items-center gap-6">
          <button
            type="button"
            onClick={() => navigate('/')}
            className="flex items-center gap-2 text-xs font-sans uppercase tracking-widest text-cream/75 hover:text-cream transition-colors"
          >
            <ArrowLeft size={14} />
            BACK TO MEALMATE
          </button>
        </div>
      </header>

      <main className="flex-1 container mx-auto px-6 py-10 grid md:grid-cols-2 gap-12 items-center">
        {/* Left: Input & chips */}
        <div className="flex flex-col gap-7">
          <div>
            <p className="text-xs font-sans uppercase tracking-[0.22em] text-cream/60 mb-4">
              YOUR FOOD ASSISTANT
            </p>
            <h1 className="font-serif text-4xl md:text-5xl font-bold leading-tight uppercase mb-4">
              TELL US WHAT
              <br />
              YOU&apos;RE HUNGRY FOR.
            </h1>
            <p className="text-sm font-sans text-cream/80 max-w-md leading-relaxed">
              Speak in Marathi, Hindi, or English. We&apos;ll compare your options and help prepare
              your order.
            </p>
          </div>

          <form onSubmit={handleSubmit} className="flex flex-col gap-3">
            <div className="flex items-center gap-3">
              <div className="relative flex-shrink-0">
                {isListening && (
                  <span
                    className="absolute inset-0 rounded-full bg-cream/35 animate-pulse-ring"
                    aria-hidden="true"
                  />
                )}
                <button
                  type="button"
                  onClick={toggleMic}
                  aria-label={isListening ? 'Stop listening' : 'Start voice input'}
                  aria-pressed={isListening}
                  className={`relative z-10 w-12 h-12 rounded-full flex items-center justify-center transition-colors ${
                    isListening
                      ? 'bg-cream text-terracotta'
                      : 'bg-cream/15 text-cream border border-cream/35 hover:bg-cream/25'
                  }`}
                >
                  {isListening ? <MicOff size={20} /> : <Mic size={20} />}
                </button>
              </div>

              <input
                ref={inputRef}
                type="text"
                value={inputValue}
                onChange={(e) => setInputValue(e.target.value)}
                placeholder="Type your food request..."
                aria-label="Food request"
                className="flex-1 bg-cream/10 border border-cream/30 text-cream placeholder-cream/45 rounded-full px-5 py-3 text-sm font-sans focus:outline-none focus:ring-2 focus:ring-butter"
              />

              <button
                type="submit"
                disabled={isSubmitting || !inputValue.trim()}
                className="bg-cream text-terracotta font-sans text-xs font-semibold uppercase tracking-widest px-5 py-3.5 rounded-full hover:bg-butter disabled:opacity-45 transition-colors flex items-center gap-2 flex-shrink-0"
              >
                <span>SEND</span>
                <Send size={14} />
              </button>
            </div>

            <div aria-live="polite" className="text-xs font-sans text-cream/75 italic min-h-4 pl-2">
              {isListening ? 'Listening...' : isSubmitting ? 'Finding the best option...' : ''}
            </div>
          </form>

          <div className="flex flex-wrap gap-2" role="list" aria-label="Suggestion chips">
            {SUGGESTION_CHIPS.map((chip) => (
              <button
                key={chip}
                type="button"
                role="listitem"
                onClick={() => handleChipClick(chip)}
                className={`px-4 py-2.5 rounded-full border text-xs font-sans transition-colors text-left ${
                  selectedChip === chip
                    ? 'bg-cream text-terracotta border-cream font-medium'
                    : 'bg-cream/10 text-cream/85 border-cream/30 hover:bg-cream/20'
                }`}
              >
                {chip}
              </button>
            ))}
          </div>
        </div>

        {/* Right: Result card */}
        <div className="flex flex-col items-center md:items-start gap-5" aria-live="polite">
          {result === 'idle' && (
            <div className="w-full max-w-sm border border-cream/20 rounded-2xl p-8 text-center">
              <p className="text-xs font-sans uppercase tracking-widest text-cream/55 mb-2">
                PRICE COMPARISON
              </p>
              <p className="text-sm font-sans text-cream/75">
                Enter or tap a food request to compare simulated Swiggy and Zomato prices.
              </p>
            </div>
          )}

          {result === 'searching' && (
            <div className="w-full max-w-sm border border-cream/20 rounded-2xl p-8 text-center animate-pulse">
              <p className="text-xs font-sans uppercase tracking-widest text-cream/70">
                Finding the best option...
              </p>
            </div>
          )}

          {result === 'found' && (
            <div className="w-full max-w-xs flex flex-col gap-4">
              <ComparisonCard className="w-full" />

              {!orderReady ? (
                <button
                  type="button"
                  onClick={() => setOrderReady(true)}
                  className="w-full bg-cream text-terracotta font-sans text-xs font-semibold uppercase tracking-widest py-4 rounded-full hover:bg-butter transition-colors"
                >
                  CONTINUE WITH ZOMATO →
                </button>
              ) : (
                <div className="bg-chocolate/70 border border-cream/25 rounded-2xl p-5 text-center">
                  <p className="text-xs font-sans uppercase tracking-widest text-butter mb-1">
                    DEMO ORDER READY
                  </p>
                  <p className="text-sm font-sans text-cream">Your order is ready to continue.</p>
                </div>
              )}
            </div>
          )}
        </div>
      </main>

      <footer className="px-6 py-4 text-center border-t border-cream/10">
        <p className="text-xs font-sans text-cream/50">
          All restaurants, dishes and prices are simulated. Not real Swiggy or Zomato data.
        </p>
      </footer>
    </div>
  );
}
