import { MapPin } from 'lucide-react';
import type { UIStrings } from '../../i18n';
import type { DabbaDropPoint } from '../../types';

interface DabbaDropPointPickerProps {
  dropPoints: DabbaDropPoint[];
  selectedDropPointId: string | null;
  onSelect: (dropPointId: string) => void;
  t: UIStrings;
}

export default function DabbaDropPointPicker({
  dropPoints,
  selectedDropPointId,
  onSelect,
  t,
}: DabbaDropPointPickerProps) {
  if (dropPoints.length === 0) return null;

  return (
    <div className="bg-cream text-charcoal rounded-2xl p-5 shadow-lg border border-charcoal/10 flex flex-col gap-3">
      <div className="flex items-center gap-2">
        <MapPin size={16} className="text-terracotta" />
        <h3 className="font-serif text-lg font-bold">{t.dabba.dropPoint.select}</h3>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
        {dropPoints.map((dp) => {
          const isSelected = dp.id === selectedDropPointId;
          return (
            <button
              key={dp.id}
              type="button"
              onClick={() => onSelect(dp.id)}
              className={`text-left rounded-xl p-3 border transition-colors ${
                isSelected
                  ? 'border-terracotta bg-terracotta/10'
                  : 'border-charcoal/15 bg-white/60 hover:border-terracotta/50'
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-sans text-xs font-semibold text-charcoal">
                  {dp.label}
                </span>
                <span className="text-[10px] font-sans px-2 py-0.5 rounded-full bg-butter/40 text-charcoal font-medium">
                  {dp.window_start}–{dp.window_end}
                </span>
              </div>
              <p className="text-[11px] font-sans text-charcoal/65 mt-1">
                {dp.campus_zone}
              </p>
            </button>
          );
        })}
      </div>
    </div>
  );
}
