import { useState, useRef } from 'react';
import MicButton from './MicButton';
import PromptChip from './PromptChip';
import PriceCard from './PriceCard';

const EXAMPLE_CHIPS = [
  'मला २०० रुपयांच्या आत व्हेज बिर्याणी हवी आहे',
  'मुझे 150 के अंदर पनीर चाहिए',
  'Veg biryani under ₹200',
  'Dinner for two, vegetarian, under ₹400',
];

interface HeroSectionProps {
  inputValue: string;
  setInputValue: (v: string) => void;
}

export default function HeroSection({ inputValue, setInputValue }: HeroSectionProps) {
  const [isListening, setIsListening] = useState(false);
  const [transcript, setTranscript] = useState('');
  const inputRef = useRef<HTMLInputElement>(null);

  function handleChipClick(chip: string) {
    setInputValue(chip);
    inputRef.current?.focus();
  }

  function handleMicToggle() {
    setIsListening((prev) => !prev);
    if (!isListening) {
      setTranscript('Listening…');
    } else {
      setTranscript('');
    }
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!inputValue.trim()) return;
    // Will wire to /api/chat in a later milestone
    console.log('Submit:', inputValue);
  }

  return (
    <section
      id="hero"
      className="relative min-h-screen flex items-center bg-terracotta overflow-hidden"
      aria-label="01. The Ask"
    >
      {/* Content */}
      <div className="relative z-10 container mx-auto px-6 pt-24 pb-16 grid md:grid-cols-2 gap-12 items-center">
        {/* Left column */}
        <div className="flex flex-col gap-8">
          {/* Section label */}
          <p className="text-xs font-sans uppercase tracking-[0.2em] text-cream/60">
            01. The Ask
          </p>

          {/* Headline */}
          <h1
            className="font-serif text-5xl md:text-6xl lg:text-7xl font-bold text-cream leading-tight uppercase"
            style={{ fontFamily: '"Playfair Display", Georgia, serif' }}
          >
            Say what you're hungry for.
          </h1>

          {/* Supporting line */}
          <p className="text-sm font-sans text-cream/80 max-w-sm leading-relaxed tracking-wide">
            Speak in Marathi, Hindi or English. We compare the final price and prepare your order.
          </p>

          {/* Input module */}
          <div className="flex flex-col gap-4">
            {/* Transcript live region */}
            <div
              aria-live="polite"
              aria-label="Voice transcript"
              className="min-h-6 text-sm font-sans text-cream/70 italic"
            >
              {transcript}
            </div>

            {/* Mic + text input row */}
            <form
              onSubmit={handleSubmit}
              className="flex items-center gap-3"
              aria-label="Food request form"
            >
              <MicButton isListening={isListening} onClick={handleMicToggle} />

              <input
                ref={inputRef}
                type="text"
                value={inputValue}
                onChange={(e) => setInputValue(e.target.value)}
                placeholder="Type your food request…"
                aria-label="Food request text input"
                className="flex-1 bg-cream/10 border border-cream/30 text-cream placeholder-cream/40
                           rounded-full px-5 py-3 text-sm font-sans
                           focus:outline-none focus:ring-2 focus:ring-cream/60
                           transition-all"
              />

              <button
                type="submit"
                className="bg-cream text-terracotta font-sans text-xs font-semibold uppercase
                           tracking-widest px-5 py-3 rounded-full
                           hover:bg-butter transition-colors
                           focus-visible:outline focus-visible:outline-2 focus-visible:outline-butter"
              >
                Send
              </button>
            </form>

            {/* Example prompt chips */}
            <div className="flex flex-wrap gap-2" role="list" aria-label="Example prompts">
              {EXAMPLE_CHIPS.map((chip) => (
                <PromptChip key={chip} label={chip} onClick={() => handleChipClick(chip)} />
              ))}
            </div>
          </div>
        </div>

        {/* Right column – art-directed visual */}
        <div className="hidden md:flex justify-center items-center" aria-hidden="true">
          <PriceCard />
        </div>
      </div>
    </section>
  );
}
