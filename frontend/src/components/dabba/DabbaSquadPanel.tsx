import { useState } from 'react';
import { Users } from 'lucide-react';
import type { UIStrings } from '../../i18n';
import type { DabbaSquad } from '../../types';

interface DabbaSquadPanelProps {
  squad: DabbaSquad | null;
  onCreateSquad: () => void;
  onJoinSquad: (inviteCode: string) => void;
  t: UIStrings;
}

export default function DabbaSquadPanel({
  squad,
  onCreateSquad,
  onJoinSquad,
  t,
}: DabbaSquadPanelProps) {
  const [code, setCode] = useState('');

  return (
    <div className="bg-cream text-charcoal rounded-2xl p-5 shadow-lg border border-charcoal/10 flex flex-col gap-3">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Users size={16} className="text-terracotta" />
          <h3 className="font-serif text-lg font-bold">{t.dabba.squad.title}</h3>
        </div>
        {squad && (
          <span className="text-xs font-mono font-semibold px-2.5 py-1 rounded-full bg-butter text-charcoal">
            {squad.invite_code}
          </span>
        )}
      </div>

      {squad ? (
        <div className="text-xs font-sans text-charcoal/80 flex flex-col gap-1.5">
          <p>
            <span className="font-semibold">{t.dabba.squad.members}:</span>{' '}
            {squad.members.length}
          </p>
          <div className="flex flex-wrap gap-1.5">
            {squad.members.map((m, idx) => (
              <span
                key={`${m}-${idx}`}
                className="px-2 py-0.5 rounded-full bg-charcoal/10 text-[11px] font-mono text-charcoal"
              >
                {m.slice(0, 10)}
              </span>
            ))}
          </div>
        </div>
      ) : (
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={onCreateSquad}
            className="px-3.5 py-2 rounded-full bg-terracotta text-cream text-xs font-sans font-semibold hover:bg-terracotta/90 transition-colors"
          >
            {t.dabba.squad.create}
          </button>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              const trimmed = code.trim().toUpperCase();
              if (trimmed) {
                onJoinSquad(trimmed);
                setCode('');
              }
            }}
            className="flex items-center gap-1.5 flex-1 min-w-0 w-full sm:w-auto sm:min-w-[180px]"
          >
            <input
              type="text"
              value={code}
              onChange={(e) => setCode(e.target.value.toUpperCase())}
              maxLength={8}
              placeholder={t.dabba.squad.placeholder}
              className="flex-1 px-3 py-1.5 rounded-full border border-charcoal/20 bg-white text-xs font-mono uppercase text-charcoal focus:outline-none focus:border-terracotta"
            />
            <button
              type="submit"
              className="px-3.5 py-1.5 rounded-full border border-charcoal/25 text-xs font-sans font-semibold text-charcoal hover:bg-charcoal/10 transition-colors"
            >
              {t.dabba.squad.join}
            </button>
          </form>
        </div>
      )}
    </div>
  );
}
