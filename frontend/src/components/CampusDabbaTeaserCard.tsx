export default function CampusDabbaTeaserCard({ className = '' }: { className?: string }) {
  return (
    <div className={`bg-cream rounded-2xl p-6 shadow-lg max-w-sm ${className}`}>
      <div className="text-xs uppercase tracking-wider text-charcoal/70 mb-3">
        Campus Dabba
      </div>
      <div className="flex items-center justify-between py-3 border-b border-charcoal/10">
        <span className="text-sm text-charcoal/70">Missed a meal?</span>
        <span className="font-serif text-xl font-bold text-charcoal">Credit carried forward</span>
      </div>
      <div className="flex items-center justify-between py-3 bg-lettuce/10 -mx-2 px-2 rounded-xl mt-1">
        <span className="text-sm font-semibold text-charcoal">
          No platform fee · No delivery fee
        </span>
        <span className="text-[9px] bg-lettuce text-cream px-2 py-0.5 rounded-full uppercase tracking-wider font-semibold">
          All-inclusive
        </span>
      </div>
    </div>
  );
}
