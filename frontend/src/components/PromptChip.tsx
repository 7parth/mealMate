interface PromptChipProps {
  label: string;
  onClick: () => void;
}

export default function PromptChip({ label, onClick }: PromptChipProps) {
  return (
    <button
      type="button"
      role="listitem"
      onClick={onClick}
      className="inline-flex items-center px-4 py-2 rounded-full border border-cream/30
                 text-xs font-sans text-cream/80 bg-cream/10
                 hover:bg-cream/20 hover:text-cream
                 transition-colors cursor-pointer
                 focus-visible:outline focus-visible:outline-2 focus-visible:outline-butter
                 max-w-xs text-left truncate"
      title={label}
    >
      {label}
    </button>
  );
}
