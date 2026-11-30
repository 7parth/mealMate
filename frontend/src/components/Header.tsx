/** MealMate wordmark – top-left header */
export default function Header() {
  return (
    <header className="fixed top-0 left-0 right-0 z-50 flex items-center justify-between px-6 py-4">
      {/* Wordmark */}
      <a href="/" className="flex items-baseline gap-0 focus-visible:outline-butter">
        <span
          className="font-serif text-2xl font-bold text-cream leading-none"
          style={{ fontFamily: '"Playfair Display", Georgia, serif' }}
        >
          Meal
        </span>
        <span
          className="font-serif text-2xl font-normal italic text-cream leading-none"
          style={{ fontFamily: '"Playfair Display", Georgia, serif' }}
        >
          mate
        </span>
        <span
          className="ml-2 text-xs font-sans uppercase tracking-widest text-cream/60 self-center"
        >
          voice food assistant
        </span>
      </a>

      {/* Nav placeholder */}
      <nav aria-label="Main navigation" className="hidden md:flex items-center gap-6">
        <a
          href="#hero"
          className="text-xs font-sans uppercase tracking-widest text-cream/80 hover:text-cream transition-colors"
        >
          Home
        </a>
        <a
          href="#order"
          className="text-xs font-sans uppercase tracking-widest text-cream/80 hover:text-cream transition-colors"
        >
          Order
        </a>
      </nav>
    </header>
  );
}
