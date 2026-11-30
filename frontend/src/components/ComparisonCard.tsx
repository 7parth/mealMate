interface ComparisonCardProps {
  className?: string;
}

export default function ComparisonCard({ className = '' }: ComparisonCardProps) {
  return (
    <div
      className={`bg-cream text-charcoal rounded-2xl px-6 py-5 shadow-xl w-72 border border-charcoal/10 ${className}`}
    >
      <p className="text-[10px] font-sans font-semibold uppercase tracking-[0.2em] text-terracotta mb-4">
        MEALMATE FOUND A MATCH
      </p>

      <div className="flex items-center justify-between py-3 border-b border-charcoal/10">
        <span className="text-xs font-sans uppercase tracking-wider text-charcoal/70">
          SWIGGY
        </span>
        <span className="font-serif text-lg font-bold text-charcoal">₹190</span>
      </div>

      <div className="flex items-center justify-between py-3 bg-lettuce/10 -mx-2 px-2 rounded-xl mt-1">
        <div className="flex items-center gap-2">
          <span className="text-xs font-sans uppercase tracking-wider text-charcoal font-semibold">
            ZOMATO
          </span>
          <span className="text-[9px] font-sans bg-lettuce text-cream px-2 py-0.5 rounded-full uppercase tracking-wider font-semibold">
            CHEAPEST
          </span>
        </div>
        <span className="font-serif text-lg font-bold text-charcoal">₹175</span>
      </div>

      <p className="text-[9px] font-sans text-charcoal/50 mt-4 uppercase tracking-[0.16em] text-center">
        SIMULATED PRICES · NOT REAL
      </p>
    </div>
  );
}
