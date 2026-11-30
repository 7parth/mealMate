interface Section {
  id: string;
  label: string;
  num: string;
  progress: number;
}

interface ScrollDotsProps {
  sections: Section[];
  activeSection: number;
  bgIsLight?: boolean;
  onSelect: (progress: number) => void;
}

export default function ScrollDots({
  sections,
  activeSection,
  bgIsLight = false,
  onSelect,
}: ScrollDotsProps) {
  return (
    <nav
      className="fixed right-6 top-1/2 -translate-y-1/2 z-40 hidden md:flex flex-col gap-3"
      aria-label="Section navigation"
    >
      {sections.map((s, i) => {
        const active = i === activeSection;
        const dotClass = bgIsLight
          ? active
            ? 'bg-charcoal scale-125'
            : 'bg-charcoal/25 hover:bg-charcoal/60'
          : active
          ? 'bg-cream scale-125'
          : 'bg-cream/35 hover:bg-cream/70';
        return (
          <button
            key={s.id}
            type="button"
            onClick={() => onSelect(s.progress)}
            aria-label={`Go to section ${s.num}: ${s.label}`}
            className={`w-2.5 h-2.5 rounded-full transition-all duration-300 ${dotClass}`}
          />
        );
      })}
    </nav>
  );
}
