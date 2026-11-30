import { useEffect, useState } from 'react';

interface ScrollProgressProps {
  bgIsLight?: boolean;
}

export default function ScrollProgress({ bgIsLight = false }: ScrollProgressProps) {
  const [progress, setProgress] = useState(0);

  useEffect(() => {
    function update() {
      const docH = document.documentElement.scrollHeight - window.innerHeight;
      const pct = docH > 0 ? Math.min(100, Math.max(0, (window.scrollY / docH) * 100)) : 0;
      setProgress(pct);
    }
    update();
    window.addEventListener('scroll', update, { passive: true });
    return () => window.removeEventListener('scroll', update);
  }, []);

  return (
    <div
      className={`fixed bottom-0 left-0 right-0 z-50 h-[3px] ${
        bgIsLight ? 'bg-charcoal/10' : 'bg-cream/15'
      }`}
      aria-hidden="true"
    >
      <div
        className={`h-full transition-[width] duration-100 ${
          bgIsLight ? 'bg-chocolate/75' : 'bg-cream/75'
        }`}
        style={{ width: `${progress}%` }}
      />
    </div>
  );
}
