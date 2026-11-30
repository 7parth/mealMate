interface Section {
  id: string;
  label: string;
  num: string;
}

interface SectionIndicatorProps {
  section: Section;
  bgIsLight?: boolean;
}

export default function SectionIndicator({ section, bgIsLight = false }: SectionIndicatorProps) {
  return (
    <div
      className="fixed left-4 top-1/2 z-30 hidden xl:block pointer-events-none"
      style={{ transform: 'translate(-50%, -50%) rotate(-90deg)', transformOrigin: 'center center' }}
      aria-hidden="true"
    >
      <p
        className={`text-[9px] font-sans uppercase tracking-[0.25em] whitespace-nowrap transition-colors duration-500 ${
          bgIsLight ? 'text-charcoal/45' : 'text-cream/45'
        }`}
      >
        SECTION {section.num} — {section.label}
      </p>
    </div>
  );
}
