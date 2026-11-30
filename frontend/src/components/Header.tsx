import { useState, useEffect } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { Menu } from 'lucide-react';
import MobileMenu from './MobileMenu';

interface HeaderProps {
  bgIsLight?: boolean;
  onJumpToProgress?: (progress: number) => void;
}

export default function Header({ bgIsLight = false, onJumpToProgress }: HeaderProps) {
  const navigate = useNavigate();
  const location = useLocation();
  const [menuOpen, setMenuOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);

  const isAssistant = location.pathname === '/assistant';
  const textClass = bgIsLight
    ? 'text-charcoal hover:text-chocolate'
    : 'text-cream hover:text-cream/80';

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 20);
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  function jumpTo(progress: number) {
    if (location.pathname !== '/') {
      navigate('/');
      return;
    }
    if (onJumpToProgress) {
      onJumpToProgress(progress);
    } else {
      window.scrollTo({ top: 0, behavior: 'smooth' });
    }
  }

  return (
    <>
      <header
        className={`fixed top-0 left-0 right-0 z-50 transition-colors duration-300 ${
          scrolled && !isAssistant ? 'backdrop-blur-sm' : ''
        }`}
      >
        <div className="page-content flex items-center justify-between py-4">
          <a
            href="/"
            onClick={(e) => {
              e.preventDefault();
              jumpTo(0);
            }}
            className={`flex items-baseline gap-0 ${bgIsLight ? 'text-charcoal' : 'text-cream'}`}
          >
            <span className="font-serif text-2xl font-bold leading-none">Meal</span>
            <span className="font-serif text-2xl font-normal italic leading-none">mate</span>
            <span
              className={`ml-2.5 text-[9px] font-sans uppercase tracking-[0.2em] self-center hidden sm:inline ${
                bgIsLight ? 'text-charcoal/65' : 'text-cream/70'
              }`}
            >
              VOICE FOOD ASSISTANT
            </span>
          </a>

          <nav className="hidden md:flex items-center gap-8" aria-label="Main navigation">
            {[
              { label: 'HOME', action: () => jumpTo(0) },
              { label: 'HOW IT WORKS', action: () => navigate('/assistant?tour=1') },
              { label: 'STORY', action: () => jumpTo(0.74) },
              { label: 'ASSISTANT', action: () => navigate('/assistant') },
            ].map(({ label, action }) => (
              <button
                key={label}
                type="button"
                onClick={action}
                className={`text-xs font-sans uppercase tracking-widest transition-colors ${textClass}`}
              >
                {label}
              </button>
            ))}
          </nav>

          <div className="hidden md:flex items-center">
            <button
              type="button"
              onClick={() => navigate('/assistant')}
              className={`group flex items-center gap-2 px-5 py-2.5 rounded-full text-xs font-sans font-semibold uppercase tracking-widest transition-colors ${
                bgIsLight
                  ? 'bg-terracotta text-cream hover:bg-chocolate'
                  : 'bg-cream text-terracotta hover:bg-butter'
              }`}
            >
              TRY MEALMATE
              <span className="transition-transform group-hover:translate-x-0.5">→</span>
            </button>
          </div>

          <button
            type="button"
            onClick={() => setMenuOpen(true)}
            aria-label="Open menu"
            className={`md:hidden p-2 min-w-[44px] min-h-[44px] flex items-center justify-center ${textClass}`}
          >
            <Menu size={22} />
          </button>
        </div>
      </header>

      <MobileMenu
        open={menuOpen}
        onClose={() => setMenuOpen(false)}
        onNavigate={(id) => {
          setMenuOpen(false);
          if (id === 'section-ask') jumpTo(0);
          else if (id === 'section-intelligence') jumpTo(0.42);
          else if (id === 'section-best-choice') jumpTo(0.74);
        }}
      />
    </>
  );
}
