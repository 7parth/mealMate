import type { UIStrings } from '../../i18n';

interface DabbaMenuWeekProps {
  menu: Record<string, string[]>;
  tallies: Record<string, number>;
  userVotes?: string[];
  onVote: (itemKey: string) => void;
  t: UIStrings;
}

function toItemKey(dish: string): string {
  return dish
    .toLowerCase()
    .split('+')[0]
    .trim()
    .replace(/[^a-z0-9]+/g, '_')
    .replace(/^_|_$/g, '');
}

export default function DabbaMenuWeek({
  menu,
  tallies,
  userVotes = [],
  onVote,
  t,
}: DabbaMenuWeekProps) {
  const days = Object.entries(menu);
  if (days.length === 0) return null;

  return (
    <div className="bg-cream text-charcoal rounded-2xl p-5 shadow-lg">
      <p className="text-xs font-sans font-semibold uppercase tracking-widest text-terracotta mb-3">
        {t.dabba.menu.title}
      </p>
      <div className="flex flex-col gap-2.5">
        {days.map(([day, items]) => (
          <div key={day} className="border-b border-charcoal/10 pb-2 last:border-none last:pb-0">
            <p className="text-[11px] font-sans font-semibold uppercase tracking-wider text-charcoal/60 mb-1">
              {day}
            </p>
            <div className="flex flex-wrap gap-2">
              {items.map((dish) => {
                const key = toItemKey(dish);
                const votes = tallies[key] ?? 0;
                const isVoted = userVotes.includes(key);
                return (
                  <button
                    key={dish}
                    type="button"
                    aria-pressed={isVoted}
                    onClick={() => onVote(key)}
                    className={`inline-flex items-center gap-2 px-3.5 min-h-[44px] py-2 rounded-full text-xs font-sans transition-colors border ${
                      isVoted
                        ? 'bg-terracotta text-cream border-terracotta font-semibold'
                        : 'bg-charcoal/5 hover:bg-butter/40 border-transparent text-charcoal'
                    }`}
                  >
                    <span>{dish}</span>
                    <span
                      className={`text-[11px] font-semibold tabular-nums ${
                        isVoted ? 'text-butter' : 'text-terracotta'
                      }`}
                    >
                      {isVoted ? '✓ ' : ''}
                      {t.dabba.menu.vote} ({votes} {t.dabba.menu.votesSuffix})
                    </span>
                  </button>
                );
              })}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
