"use client";

interface Props {
  onSimulateNoise: () => void;
  onSimulateLowConfidence: () => void;
  onSimulatePlatformDown: (platform: "swiggy" | "zomato") => void;
  onRestorePlatforms: () => void;
  downPlatforms: string[];
  disabled?: boolean;
}

export default function DemoControls({
  onSimulateNoise,
  onSimulateLowConfidence,
  onSimulatePlatformDown,
  onRestorePlatforms,
  downPlatforms,
  disabled,
}: Props) {
  const btn = "px-3 py-1.5 text-xs font-medium rounded-lg transition-colors disabled:opacity-40";

  return (
    <div className="border border-dashed border-slate-300 rounded-2xl p-3 bg-slate-50">
      <p className="text-[10px] font-bold uppercase tracking-widest text-slate-400 mb-2">
        Demo controls
      </p>
      <div className="flex flex-wrap gap-2">
        <button
          onClick={onSimulateNoise}
          disabled={disabled}
          className={`${btn} bg-slate-200 hover:bg-slate-300 text-slate-700`}
        >
          🔊 Noisy input
        </button>
        <button
          onClick={onSimulateLowConfidence}
          disabled={disabled}
          className={`${btn} bg-slate-200 hover:bg-slate-300 text-slate-700`}
        >
          🤔 Low confidence
        </button>
        <button
          onClick={() => onSimulatePlatformDown("swiggy")}
          disabled={disabled || downPlatforms.includes("swiggy")}
          className={`${btn} ${
            downPlatforms.includes("swiggy")
              ? "bg-orange-200 text-orange-700 cursor-default"
              : "bg-orange-100 hover:bg-orange-200 text-orange-700"
          }`}
        >
          {downPlatforms.includes("swiggy") ? "⚠️ Swiggy down" : "⬇ Swiggy down"}
        </button>
        <button
          onClick={() => onSimulatePlatformDown("zomato")}
          disabled={disabled || downPlatforms.includes("zomato")}
          className={`${btn} ${
            downPlatforms.includes("zomato")
              ? "bg-red-200 text-red-700 cursor-default"
              : "bg-red-100 hover:bg-red-200 text-red-700"
          }`}
        >
          {downPlatforms.includes("zomato") ? "⚠️ Zomato down" : "⬇ Zomato down"}
        </button>
        {downPlatforms.length > 0 && (
          <button
            onClick={onRestorePlatforms}
            disabled={disabled}
            className={`${btn} bg-emerald-100 hover:bg-emerald-200 text-emerald-700`}
          >
            ✅ Restore all
          </button>
        )}
      </div>
    </div>
  );
}
