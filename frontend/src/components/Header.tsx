import { useState, useEffect } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { Menu, X } from 'lucide-react';
import MobileMenu from './MobileMenu';

interface HeaderProps {
  bgIsLight?: boolean;
  activeSection?: number;
}

export default function Header({ bgIsLight = false, activeSection = 0 }: HeaderProps) {
  const navigate  = useNavigate();
  const location  = useLocation();
  const [menuOpen, setMenuOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);

  const isAssistant = location.pathname === '/assistant';
  const textClass   = bgIsLight
    ? 'text-charcoal hover:text-chocolate'
    : 'text-cream hover:text-cream/80';
  const logoColor   = bgIsLight ? 'text-charcoal' : 'text-cream';

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 20);
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  function scrollTo(id: string) {
    if (location.pathname !== '/') { navigate('/'); setTimeout(() => scroll(id), 300); return; }
    scroll(id);
  }
  function scroll(id: string) {
    document.getElementById(id)?.scrollIntoView({ behavior: 'smooth' });
  }

  return (
    <>
      <header
        className={`fixed top-0 left-0 right-0 z-50 flex items-center justify-between
                    px-6 md:px-10 py-4 transition-all duration-300
                    ${scrolled && !isAssistant ? 'backdrop-blur-sm' : ''}`}
      >
        {/* Logo */}
        <a
          href="/"
          className={`flex items-baseline gap-0 focus-visible:outline-2 focus-visible:outline-butter ${logoColor}`}
        >
          <span className="font-serif text-2xl font-bold leading-none">Meal</span>
          <span className="font-serif text-2xl font-normal italic leading-none">mate</span>
          <span className={`ml-2 text-[9px] font-sans uppercase tracking-widest self-center
                            ${bgIsLight ? 'text-charcoal/50' : 'text-cream/50'}`}>
            Voice Food Assistant
          </span>
        </a>

        {/* Desktop nav */}
        <nav className="hidden md:flex items-center gap-8" aria-label="Main navigation">
          {[
            { label: 'Home',          action: () => scrollTo('section-ask')           },
            { label: 'How It Works',  action: () => scrollTo('section-intelligence')  },
            { label: 'Story',         action: () => scrollTo('section-best-choice')   },
            { label: 'Assistant',     action: () => navigate('/assistant')             },
          ].map(({ label, action }) => (
            <button
              key={label}
              onClick={action}
              className={`text-xs font-sans uppercase tracking-widest transition-colors ${textClass}`}
            >
              {label}
            </button>
          ))}
        </nav>

        {/* CTA */}
        <div className="hidden md:flex items-center gap-4">
          <button
            onClick={() => navigate('/assistant')}
            className={`group flex items-center gap-2 px-5 py-2.5 rounded-full
                        text-xs font-sans font-semibold uppercase tracking-widest transition-colors
                        ${bgIsLight
                          ? 'bg-terracotta text-cream hover:bg-chocolate'
                          : 'bg-cream text-terracotta hover:bg-butter'}`}
          >
            Try MealMate
            <span className="transition-transform group-hover:translate-x-0.5">→</span>
          </button>
        </div>

        {/* Mobile hamburger */}
        <button
          type="button"
          onClick={() => setMenuOpen(true)}
          aria-label="Open menu"
          className={`md:hidden p-2 ${textClass}`}
        >
          <Menu size={22} />
        </button>
      </header>

      <MobileMenu
        open={menuOpen}
        onClose={() => setMenuOpen(false)}
        onNavigate={(id) => { setMenuOpen(false); scrollTo(id); }}
      />
    </>
  );
}
