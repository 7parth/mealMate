import { useState, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { Mic, MicOff, Send, ArrowLeft } from 'lucide-react';
import ComparisonCard from '../components/ComparisonCard';

const CHIPS = [
  'मला ₹२०० रुपयांमध्ये व्हेज बिर्याणी हवी आहे',
  'मुझे 150 के अंदर पनीर चाहिए',
  'Veg biryani under ₹200',
  'Dinner for two, vegetarian, under ₹400',
];

type ResultState = 'idle' | 'searching' | 'found';

export default function AssistantPage() {
  const navigate = useNavigate();
  const inputRef  = useRef<HTMLInputElement>(null);
  const liveRef   = useRef<HTMLDivElement>(null);

  const [inputValue,    setInputValue]    = useState('');
  const [isListening,   setIsListening]   = useState(false);
  const [isSubmitting,  setIsSubmitting]  = useState(false);
  const [selectedChip,  setSelectedChip]  = useState<string | null>(null);
  const [result,        setResult]        = useState<ResultState>('idle');
  const [orderReady,    setOrderReady]    = useState(false);
  const [recognition,   setRecognition]   = useState<SpeechRecognition | null>(null);

  /* ── Microphone ───────────────────────────────────────────────── */
  function toggleMic() {
    if (isListening) {
      recognition?.stop();
      setIsListening(false);
      return;
    }

    const SR = window.SpeechRecognition ?? (window as any).webkitSpeechRecognition;
    if (!SR) {
      alert('Voice input is not supported in this browser. Please type your request.');
      return;
    }

    const r = new SR();
    r.lang = 'en-IN';
    r.interimResults = true;
    r.continuous     = false;

    r.onresult = (e: SpeechRecognitionEvent) => {
      const transcript = Array.from(e.results)
        .map(r => r[0].transcript)
        .join('');
      setInputValue(transcript);
    };
    r.onend = () => { setIsListening(false); };
    r.onerror = () => { setIsListening(false); };

    r.start();
    setRecognition(r);
    setIsListening(true);
  }

  /* ── Chip click ───────────────────────────────────────────────── */
  function handleChip(chip: string) {
    setSelectedChip(chip);
    setInputValue(chip);
    inputRef.current?.focus();
  }

  /* ── Submit ───────────────────────────────────────────────────── */
  async function handleSubmit(e?: React.FormEvent) {
    e?.preventDefault();
    if (!inputValue.trim() || isSubmitting) return;

    setIsSubmitting(true);
    setResult('searching');

    try {
      const res = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: inputValue, language: 'en', sessionId: 'demo' }),
      });
      await res.json();
    } catch (_) { /* stub — always show result */ }

    // Always show simulated result for the demo
    setResult('found');
    setIsSubmitting(false);

    // Speak reply
    if (window.speechSynthesis) {
      const utt = new SpeechSynthesisUtterance('MealMate found a match. Zomato is cheapest at 175 rupees.');
      window.speechSynthesis.speak(utt);
    }
  }

  return (
    <div className="min-h-screen bg-terracotta text-cream flex flex-col">

      {/* ── Compact header ─────────────────────────────────────── */}
      <header className="flex items-center justify-between px-6 py-5 flex-shrink-0">
        {/* Logo */}
        <a href="/" className="flex items-baseline gap-0">
          <span className="font-serif text-xl font-bold text-cream leading-none">Meal</span>
          <span className="font-serif text-xl font-normal italic text-cream leading-none">mate</span>
        </a>

        {/* Back link */}
        <button
          onClick={() => navigate('/')}
          className="flex items-center gap-2 text-xs font-sans uppercase tracking-widest
                     text-cream/60 hover:text-cream transition-colors"
        >
          <ArrowLeft size={14} />
          Back to Home
        </button>
      </header>

      {/* ── Main content ───────────────────────────────────────── */}
      <main className="flex-1 container mx-auto px-6 pb-10 grid md:grid-cols-2 gap-12 items-start pt-8">

        {/* ── Left: Interaction ── */}
        <div className="flex flex-col gap-8">
          <div>
            <p className="text-xs font-sans uppercase tracking-[0.22em] text-cream/50 mb-4">
              Your Food Assistant
            </p>
            <h1 className="font-serif text-4xl md:text-5xl font-bold text-cream leading-tight uppercase">
              Tell us what<br />you're hungry for.
            </h1>
            <p className="mt-4 text-sm font-sans text-cream/70 max-w-sm leading-relaxed">
              Speak in Marathi, Hindi, or English. We'll compare your options
              and help prepare your order.
            </p>
          </div>

          {/* Input form */}
          <form onSubmit={handleSubmit} className="flex flex-col gap-4">
            {/* Mic + input + send row */}
            <div className="flex items-center gap-3">
              {/* Mic button */}
              <div className="relative flex-shrink-0">
                {isListening && (
                  <span className="absolute inset-0 rounded-full bg-cream/30 animate-pulse-ring" aria-hidden="true" />
                )}
                <button
                  type="button"
                  onClick={toggleMic}
                  aria-label={isListening ? 'Stop listening' : 'Start voice input'}
                  aria-pressed={isListening}
                  className={`relative z-10 w-14 h-14 rounded-full flex items-center justify-center
                              transition-colors focus-visible:outline focus-visible:outline-2
                              focus-visible:outline-butter
                              ${isListening
                                ? 'bg-cream text-terracotta'
                                : 'bg-cream/15 text-cream border border-cream/30 hover:bg-cream/25'}`}
                >
                  {isListening ? <MicOff size={20} /> : <Mic size={20} />}
                </button>
              </div>

              {/* Text input */}
              <input
                ref={inputRef}
                type="text"
                value={inputValue}
                onChange={e => setInputValue(e.target.value)}
                onKeyDown={e => e.key === 'Enter' && handleSubmit()}
                placeholder="Type your food request…"
                aria-label="Food request"
                className="flex-1 bg-cream/10 border border-cream/25 text-cream placeholder-cream/35
                           rounded-full px-5 py-3.5 text-sm font-sans
                           focus:outline-none focus:ring-2 focus:ring-cream/50 transition-all"
              />

              {/* Send button */}
              <button
                type="submit"
                disabled={isSubmitting || !inputValue.trim()}
                className="flex-shrink-0 w-14 h-14 rounded-full bg-cream text-terracotta
                           flex items-center justify-center
                           hover:bg-butter disabled:opacity-40 transition-colors
                           focus-visible:outline focus-visible:outline-2 focus-visible:outline-butter"
                aria-label="Send request"
              >
                <Send size={18} />
              </button>
            </div>

            {/* Listening status */}
            <div aria-live="polite" className="text-xs font-sans text-cream/60 italic min-h-4 pl-2">
              {isListening ? 'Listening…' : isSubmitting ? 'Finding the best option…' : ''}
            </div>
          </form>

          {/* Suggestion chips */}
          <div>
            <p className="text-xs font-sans uppercase tracking-widest text-cream/40 mb-3">
              Try these
            </p>
            <div className="flex flex-wrap gap-2" role="list" aria-label="Example requests">
              {CHIPS.map(chip => (
                <button
                  key={chip}
                  type="button"
                  role="listitem"
                  onClick={() => handleChip(chip)}
                  title={chip}
                  className={`inline-block max-w-[200px] truncate px-4 py-2 rounded-full border text-xs font-sans
                               transition-colors focus-visible:outline focus-visible:outline-2
                               focus-visible:outline-butter text-left
                               ${selectedChip === chip
                                 ? 'bg-cream text-terracotta border-cream'
                                 : 'bg-cream/10 text-cream/80 border-cream/25 hover:bg-cream/20 hover:text-cream'
                               }`}
                >
                  {chip}
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* ── Right: Result card ── */}
        <div className="flex flex-col gap-6">
          {result === 'idle' && (
            <div className="border border-cream/15 rounded-2xl p-8 text-center">
              <p className="text-xs font-sans uppercase tracking-widest text-cream/30 mb-3">
                Results appear here
              </p>
              <p className="text-sm font-sans text-cream/50">
                Submit a request to compare prices across Swiggy and Zomato.
              </p>
            </div>
          )}

          {result === 'searching' && (
            <div className="border border-cream/15 rounded-2xl p-8 text-center animate-pulse">
              <p className="text-xs font-sans uppercase tracking-widest text-cream/50 mb-2">
                MealMate is thinking…
              </p>
              <p className="text-sm font-sans text-cream/40">Comparing prices across platforms</p>
            </div>
          )}

          {result === 'found' && (
            <div className="flex flex-col gap-4">
              {/* Result live region for screen readers */}
              <div ref={liveRef} aria-live="assertive" className="sr-only">
                MealMate found a match. Zomato is cheapest at 175 rupees.
              </div>

              <ComparisonCard />

              {!orderReady ? (
                <button
                  onClick={() => setOrderReady(true)}
                  className="w-full bg-cream text-terracotta font-sans text-xs font-semibold
                             uppercase tracking-widest py-4 rounded-full
                             hover:bg-butter transition-colors
                             focus-visible:outline focus-visible:outline-2 focus-visible:outline-butter"
                >
                  Continue with Zomato →
                </button>
              ) : (
                <div className="border border-cream/20 rounded-2xl p-6 text-center">
                  <p className="text-xs font-sans uppercase tracking-widest text-butter mb-2">
                    Demo Order Ready
                  </p>
                  <p className="text-sm font-sans text-cream/70">
                    Your order is ready to continue.
                  </p>
                  <p className="text-xs font-sans text-cream/40 mt-2">
                    No real order or payment takes place.
                  </p>
                </div>
              )}
            </div>
          )}
        </div>

      </main>

      {/* Footer */}
      <footer className="px-6 py-5 text-center border-t border-cream/10">
        <p className="text-xs font-sans text-cream/30 tracking-wide">
          All restaurants, dishes and prices are simulated. Not real Swiggy or Zomato data.
        </p>
      </footer>
    </div>
  );
}
