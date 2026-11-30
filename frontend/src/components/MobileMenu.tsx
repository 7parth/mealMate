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

  useEffect(() => {
    document.body.style.overflow = open ? 'hidden' : '';
    return () => {
      document.body.style.overflow = '';
    };
  }, [open]);

  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  }, [onClose]);

  if (!open) return null;

  const links = [
    { label: 'HOME', action: () => onNavigate('section-ask') },
    {
      label: 'HOW IT WORKS',
      action: () => {
        onClose();
        navigate('/assistant?tour=1');
      },
    },
    { label: 'STORY', action: () => onNavigate('section-best-choice') },
    {
      label: 'OPEN ASSISTANT',
      action: () => {
        onClose();
        navigate('/assistant');
      },
    },
  ];

  return (
    <div
      className="fixed inset-0 z-[100] bg-chocolate/95 backdrop-blur-sm flex flex-col"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-label="Navigation menu"
    >
      <div className="flex flex-col h-full px-8 py-6" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center justify-between mb-16">
          <span className="font-serif text-2xl text-cream">
            Meal<em>mate</em>
          </span>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close menu"
            className="p-2 min-w-[44px] min-h-[44px] flex items-center justify-center text-cream/70 hover:text-cream transition-colors"
          >
            <X size={22} />
          </button>
        </div>

        <nav className="flex flex-col gap-6" aria-label="Mobile navigation">
          {links.map(({ label, action }) => (
            <button
              key={label}
              type="button"
              onClick={action}
              className="text-left font-serif text-3xl text-cream/85 hover:text-cream transition-colors uppercase py-1"
            >
              {label}
            </button>
          ))}
        </nav>

        <p className="mt-auto text-xs font-sans text-cream/40 tracking-wider">
          SIMULATED PRICES · NOT REAL
        </p>
      </div>
    </div>
  );
}
