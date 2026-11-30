/** Art-directed price comparison card – SVG + CSS only, no photos */
export default function PriceCard() {
  return (
    <div className="relative w-72 h-72 flex items-center justify-center animate-float">
      {/* Large cream plate circle */}
      <svg
        viewBox="0 0 288 288"
        xmlns="http://www.w3.org/2000/svg"
        className="absolute inset-0 w-full h-full"
        aria-hidden="true"
      >
        <circle cx="144" cy="144" r="130" fill="#F5F0DF" opacity="0.12" />
        <circle cx="144" cy="144" r="110" fill="#F5F0DF" opacity="0.08" />
      </svg>

      {/* Price comparison receipt card */}
      <div
        className="relative z-10 bg-cream text-charcoal rounded-2xl px-6 py-5 shadow-lg w-56"
        style={{ fontFamily: 'Inter, system-ui, sans-serif' }}
      >
        {/* DEMO label */}
        <p className="text-xs font-sans font-semibold uppercase tracking-widest text-terracotta mb-3">
          DEMO
        </p>

        {/* Swiggy row */}
        <div className="flex items-center justify-between py-2 border-b border-charcoal/10">
          <span className="text-xs font-sans uppercase tracking-wide text-charcoal/60">
            Swiggy
          </span>
          <span className="text-sm font-serif font-bold text-charcoal" style={{ fontFamily: '"Playfair Display", Georgia, serif' }}>
            ₹190
          </span>
        </div>

        {/* Zomato row */}
        <div className="flex items-center justify-between py-2">
          <span className="text-xs font-sans uppercase tracking-wide text-charcoal/60">
            Zomato
          </span>
          <div className="flex items-center gap-2">
            <span
              className="text-[10px] font-sans bg-lettuce text-cream px-2 py-0.5 rounded-full uppercase tracking-wider"
            >
              cheapest
            </span>
            <span className="text-sm font-serif font-bold text-charcoal" style={{ fontFamily: '"Playfair Display", Georgia, serif' }}>
              ₹175
            </span>
          </div>
        </div>

        {/* Disclaimer */}
        <p className="text-[9px] font-sans text-charcoal/40 mt-3 uppercase tracking-wider">
          Simulated prices · not real
        </p>
      </div>
    </div>
  );
}
