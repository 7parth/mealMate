interface Section { id: string; label: string; num: string; }

interface SectionIndicatorProps {
  section: Section;
}

export default function SectionIndicator({ section }: SectionIndicatorProps) {
  return (
    <div
      className="fixed left-4 top-1/2 z-40 hidden md:block"
      style={{ transform: 'translate(-50%, -50%) rotate(-90deg)', transformOrigin: 'center center' }}
      aria-hidden="true"
    >
      <p className="text-[9px] font-sans uppercase tracking-[0.25em] text-cream/35 whitespace-nowrap transition-all duration-500">
        Section {section.num} — {section.label}
      </p>
    </div>
  );
}
