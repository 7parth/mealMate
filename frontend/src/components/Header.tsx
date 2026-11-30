import { Link, useLocation } from 'react-router-dom';

export default function Header() {
  const { pathname } = useLocation();

  return (
    <header className="w-full px-6 md:px-10 py-5 flex items-center justify-between">
      <Link to="/" className="flex items-baseline gap-0 text-cream">
        <span className="font-serif text-2xl font-bold leading-none">Meal</span>
        <span className="font-serif text-2xl font-normal italic leading-none">mate</span>
      </Link>

      <nav className="flex items-center gap-6" aria-label="Main navigation">
        <Link
          to="/"
          className={`text-xs font-sans uppercase tracking-widest transition-colors ${
            pathname === '/' ? 'text-cream font-semibold' : 'text-cream/70 hover:text-cream'
          }`}
        >
          Home
        </Link>
        <Link
          to="/assistant"
          className={`text-xs font-sans uppercase tracking-widest transition-colors ${
            pathname === '/assistant' ? 'text-cream font-semibold' : 'text-cream/70 hover:text-cream'
          }`}
        >
          Assistant
        </Link>
      </nav>
    </header>
  );
}
