interface Section { id: string; label: string; num: string; }

interface ScrollDotsProps {
  sections: Section[];
  activeSection: number;
}

export default function ScrollDots({ sections, activeSection }: ScrollDotsProps) {
  return (
    <nav
      className="fixed right-5 top-1/2 -translate-y-1/2 z-40 hidden md:flex flex-col gap-3"
      aria-label="Section navigation"
    >
      {sections.map((s, i) => (
        <button
          key={s.id}
          onClick={() => document.getElementById(`section-${s.id}`)?.scrollIntoView({ behavior: 'smooth' })}
          aria-label={`Go to section ${s.num}: ${s.label}`}
          className={`w-2.5 h-2.5 rounded-full transition-all duration-300
                      focus-visible:outline focus-visible:outline-2 focus-visible:outline-butter
                      ${i === activeSection
                        ? 'bg-cream scale-125'
                        : 'bg-cream/30 hover:bg-cream/60'}`}
        />
      ))}
    </nav>
  );
}
