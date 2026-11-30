import { useState, useRef } from 'react';
import { Mic } from 'lucide-react';
import Header from '../components/Header';

const EXAMPLE_CHIPS = [
  'मला ₹२०० च्या आत व्हेज बिर्याणी हवी आहे',
  'मुझे 150 के अंदर पनीर चाहिए',
  'Veg biryani under ₹200',
];

export default function HomePage() {
  const [query, setQuery] = useState('');
  const inputRef = useRef<HTMLInputElement>(null);

  function handleChipClick(chip: string) {
    setQuery(chip);
    inputRef.current?.focus();
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!query.trim()) return;
  }

  return (
    <div className="min-h-screen bg-terracotta text-cream flex flex-col">
      <Header />

      <main className="flex-1 flex flex-col justify-center max-w-2xl mx-auto w-full px-6 py-12">
        <h1 className="font-serif text-4xl sm:text-5xl md:text-6xl font-bold uppercase leading-tight tracking-tight mb-6">
          SAY WHAT YOU&apos;RE HUNGRY FOR.
        </h1>

        <p className="text-sm font-sans text-cream/80 mb-8 max-w-md leading-relaxed">
          Speak or type in Marathi, Hindi or English. Simulated Swiggy and Zomato comparison.
        </p>

        <form onSubmit={handleSubmit} className="flex items-center gap-3 mb-6">
          <button
            type="button"
            aria-label="Voice input"
            className="w-12 h-12 rounded-full bg-cream/15 border border-cream/35 text-cream flex items-center justify-center hover:bg-cream/25 transition-colors flex-shrink-0"
          >
            <Mic size={20} />
          </button>

          <input
            ref={inputRef}
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Type your food request..."
            aria-label="Food request"
            className="flex-1 bg-cream/10 border border-cream/30 text-cream placeholder-cream/50 rounded-full px-5 py-3 text-sm font-sans focus:outline-none focus:ring-2 focus:ring-butter"
          />

          <button
            type="submit"
            className="bg-cream text-terracotta font-sans text-xs font-semibold uppercase tracking-widest px-5 py-3.5 rounded-full hover:bg-butter transition-colors flex-shrink-0"
          >
            Send
          </button>
        </form>

        <div className="flex flex-wrap gap-2" role="list" aria-label="Example prompts">
          {EXAMPLE_CHIPS.map((chip) => (
            <button
              key={chip}
              type="button"
              role="listitem"
              onClick={() => handleChipClick(chip)}
              className="px-4 py-2 rounded-full border border-cream/30 bg-cream/10 text-xs font-sans text-cream/90 hover:bg-cream/20 transition-colors text-left"
            >
              {chip}
            </button>
          ))}
        </div>
      </main>

      <footer className="px-6 py-5 text-center">
        <p className="text-xs font-sans text-cream/60">
          All restaurants, dishes and prices are simulated. Not real Swiggy or Zomato data.
        </p>
      </footer>
    </div>
  );
}
