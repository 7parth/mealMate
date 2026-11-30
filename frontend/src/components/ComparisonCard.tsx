interface ComparisonCardProps {
  className?: string;
}

export default function ComparisonCard({ className = '' }: ComparisonCardProps) {
  return (
    <div
      className={`bg-cream text-charcoal rounded-2xl px-6 py-5 shadow-xl w-64 ${className}`}
      style={{ fontFamily: 'Inter, system-ui, sans-serif' }}
    >
      {/* Header */}
      <p className="text-[9px] font-sans font-semibold uppercase tracking-[0.2em] text-terracotta mb-4">
        MealMate Found a Match
      </p>

      {/* Swiggy row */}
      <div className="flex items-center justify-between py-3 border-b border-charcoal/8">
        <div className="flex items-center gap-2">
          <span className="w-2 h-2 rounded-full bg-orange-500 flex-shrink-0" />
          <span className="text-xs font-sans uppercase tracking-wider text-charcoal/60">Swiggy</span>
        </div>
        <span className="font-serif text-lg font-bold text-charcoal" style={{ fontFamily: '"Playfair Display", Georgia, serif' }}>
          ₹190
        </span>
      </div>

      {/* Zomato row — cheapest */}
      <div className="flex items-center justify-between py-3 bg-lettuce/8 -mx-1 px-1 rounded-xl mt-1">
        <div className="flex items-center gap-2">
          <span className="w-2 h-2 rounded-full bg-tomato flex-shrink-0" />
          <span className="text-xs font-sans uppercase tracking-wider text-charcoal/70 font-medium">Zomato</span>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-[9px] font-sans bg-lettuce text-cream px-2.5 py-1 rounded-full uppercase tracking-wider font-semibold">
            Cheapest
          </span>
          <span className="font-serif text-lg font-bold text-charcoal" style={{ fontFamily: '"Playfair Display", Georgia, serif' }}>
            ₹175
          </span>
        </div>
      </div>

      {/* Disclaimer */}
      <p className="text-[8px] font-sans text-charcoal/35 mt-4 uppercase tracking-[0.15em] text-center">
        Simulated Prices · Not Real
      </p>
    </div>
  );
}
