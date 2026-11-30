import { useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { X } from 'lucide-react';

interface MobileMenuProps {
  open: boolean;
  onClose: () => void;
  onNavigate: (sectionId: string) => void;
}

export default function MobileMenu({ open, onClose, onNavigate }: MobileMenuProps) {
  const navigate = useNavigate();

  /* Lock body scroll while open */
  useEffect(() => {
    document.body.style.overflow = open ? 'hidden' : '';
    return () => { document.body.style.overflow = ''; };
  }, [open]);

  /* Escape key */
  useEffect(() => {
    const handler = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose(); };
    window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  }, [onClose]);

  if (!open) return null;

  const links = [
    { label: 'Home',           action: () => onNavigate('section-ask')          },
    { label: 'How It Works',   action: () => onNavigate('section-intelligence') },
    { label: 'Story',          action: () => onNavigate('section-best-choice')  },
    { label: 'Open Assistant', action: () => { onClose(); navigate('/assistant'); } },
  ];

  return (
    /* Overlay — click outside closes */
    <div
      className="fixed inset-0 z-[100] bg-chocolate/95 backdrop-blur-sm flex flex-col"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-label="Navigation menu"
    >
      {/* Inner panel — stop propagation so clicking inside doesn't close */}
      <div className="flex flex-col h-full px-8 py-6" onClick={e => e.stopPropagation()}>
        {/* Header */}
        <div className="flex items-center justify-between mb-16">
          <span className="font-serif text-2xl text-cream">
            Meal<em>mate</em>
          </span>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close menu"
            className="p-2 text-cream/60 hover:text-cream transition-colors"
          >
            <X size={22} />
          </button>
        </div>

        {/* Links */}
        <nav className="flex flex-col gap-6" aria-label="Mobile navigation">
          {links.map(({ label, action }) => (
            <button
              key={label}
              onClick={action}
              className="text-left font-serif text-4xl text-cream/80 hover:text-cream
                         transition-colors uppercase"
            >
              {label}
            </button>
          ))}
        </nav>

        {/* Footer note */}
        <p className="mt-auto text-xs font-sans text-cream/25 tracking-wider">
          Simulated prices · Not real data
        </p>
      </div>
    </div>
  );
}
