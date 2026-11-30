import { useEffect, useState } from 'react';

export default function ScrollProgress() {
  const [progress, setProgress] = useState(0);

  useEffect(() => {
    function update() {
      const docH   = document.documentElement.scrollHeight - window.innerHeight;
      const pct    = docH > 0 ? (window.scrollY / docH) * 100 : 0;
      setProgress(pct);
    }
    window.addEventListener('scroll', update, { passive: true });
    return () => window.removeEventListener('scroll', update);
  }, []);

  return (
    <div
      className="fixed bottom-0 left-0 right-0 z-50 h-[2px] bg-cream/10"
      aria-hidden="true"
    >
      <div
        className="h-full bg-cream/60 transition-[width] duration-100"
        style={{ width: `${progress}%` }}
      />
    </div>
  );
}
