import { useEffect, useState } from 'react';
import { ChevronDown, ChevronUp, ShieldCheck, Terminal, Trash2 } from 'lucide-react';
import type { TurnTrace } from '../../types';
import {
  clearActionLogs,
  getActionLogs,
  isDebugUiEnabled,
  subscribeActionLogs,
  type ActionLogEntry,
} from '../../utils/actionLogger';

interface JudgeTraceDrawerProps {
  trace: TurnTrace | null;
}

const TIER_BADGE: Record<string, string> = {
  T0: 'bg-lettuce/90 text-cream',
  T1: 'bg-butter text-charcoal',
  T2: 'bg-cream text-terracotta',
};

export default function JudgeTraceDrawer({ trace }: JudgeTraceDrawerProps) {
  const [open, setOpen] = useState(false);
  const [tab, setTab] = useState<'trace' | 'logs'>('trace');
  const [actionLogs, setActionLogs] = useState<ActionLogEntry[]>(() => getActionLogs());

  useEffect(() => {
    return subscribeActionLogs(() => {
      setActionLogs(getActionLogs());
    });
  }, []);

  if (!isDebugUiEnabled()) return null;
  if (!trace && actionLogs.length === 0) return null;

  return (
    <div className="page-content pt-2">
      <div className="rounded-2xl border border-cream/20 bg-chocolate/45 text-cream text-xs font-sans overflow-hidden">
        <button
          type="button"
          onClick={() => setOpen((v) => !v)}
          aria-expanded={open}
          className="w-full px-4 py-2 flex items-center justify-between gap-2 hover:bg-cream/5 transition-colors"
        >
          <span className="inline-flex items-center gap-2 font-semibold uppercase tracking-wider text-[11px]">
            <ShieldCheck size={14} className="text-butter" />
            {trace
              ? `Judge Trace (${trace.trace_id}) · ${trace.path === 'planner' ? 'LLM Planner' : 'Rule / Semantic Path'}`
              : 'Action & Chat Logger'}
            <span className="px-2 py-0.5 rounded-full text-[10px] bg-cream/15 text-cream/90">
              {actionLogs.length} logs
            </span>
            {trace?.tool_calls.map((tc, i) => (
              <span
                key={`${tc.tool}-${i}`}
                className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${TIER_BADGE[tc.tier] ?? 'bg-cream/20 text-cream'}`}
              >
                {tc.tier}: {tc.tool}
              </span>
            ))}
          </span>
          {open ? <ChevronUp size={15} /> : <ChevronDown size={15} />}
        </button>

        {open && (
          <div className="px-4 pb-3 pt-2 border-t border-cream/10 flex flex-col gap-2.5 text-[11px]">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-1.5">
                {trace && (
                  <button
                    type="button"
                    onClick={() => setTab('trace')}
                    className={`px-2.5 py-1 rounded-full text-[10px] font-semibold uppercase tracking-wider ${
                      tab === 'trace' ? 'bg-butter text-charcoal' : 'bg-cream/10 text-cream/80'
                    }`}
                  >
                    Turn Trace
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => setTab('logs')}
                  className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[10px] font-semibold uppercase tracking-wider ${
                    tab === 'logs' || !trace ? 'bg-butter text-charcoal' : 'bg-cream/10 text-cream/80'
                  }`}
                >
                  <Terminal size={11} />
                  Action Logs ({actionLogs.length})
                </button>
              </div>
              {(tab === 'logs' || !trace) && actionLogs.length > 0 && (
                <button
                  type="button"
                  onClick={clearActionLogs}
                  className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-cream/10 hover:bg-cream/20 text-[10px] text-cream/80"
                >
                  <Trash2 size={11} />
                  Clear
                </button>
              )}
            </div>

            {tab === 'trace' && trace ? (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
            <div>
              <span className="text-cream/60 uppercase tracking-wider">Heard Text:</span>{' '}
              <span className="text-cream font-medium">“{trace.heard_text}”</span>
            </div>
            <div>
              <span className="text-cream/60 uppercase tracking-wider">Corrected Text:</span>{' '}
              <span className="text-butter font-medium">“{trace.corrected_text}”</span>
            </div>
            <div>
              <span className="text-cream/60 uppercase tracking-wider">N-Best:</span>{' '}
              <span className="text-cream/90">
                {trace.nbest
                  .map((n) =>
                    n.confidence !== null && n.confidence !== undefined
                      ? `${n.text} (${n.confidence.toFixed(2)})`
                      : n.text
                  )
                  .join(' | ')}
              </span>
            </div>
            <div>
              <span className="text-cream/60 uppercase tracking-wider">ASR Edits:</span>{' '}
              <span className="text-cream/90">
                {trace.asr_edits.length > 0
                  ? trace.asr_edits.map((e) => `${e.from} → ${e.to} (${e.score})`).join(', ')
                  : 'None'}
              </span>
            </div>
            <div>
              <span className="text-cream/60 uppercase tracking-wider">Intent / Plan:</span>{' '}
              <span className="text-cream/90">
                {trace.plan ? `${trace.plan.tool}(${JSON.stringify(trace.plan.args)})` : trace.routed_intent ?? '—'}
              </span>
            </div>
            <div>
              <span className="text-cream/60 uppercase tracking-wider">Policy Decision:</span>{' '}
              <span className="text-cream/90">{trace.policy_decision ?? '—'}</span>
              {trace.fallback_reason && (
                <span className="ml-2 text-butter">(fallback: {trace.fallback_reason})</span>
              )}
            </div>
            {trace.confirmation && (
              <div className="md:col-span-2 bg-cream/10 rounded-xl px-3 py-1.5 text-cream/90">
                <span className="text-butter font-semibold uppercase tracking-wider mr-1.5">
                  Confirmation:
                </span>
                {JSON.stringify(trace.confirmation)}
              </div>
            )}
              </div>
            ) : (
              <div className="max-h-56 overflow-y-auto rounded-xl bg-charcoal/70 border border-cream/10 p-2.5 font-mono text-[11px] flex flex-col gap-1">
                {actionLogs.length === 0 ? (
                  <p className="text-cream/60">No actions logged yet.</p>
                ) : (
                  [...actionLogs].reverse().map((entry) => (
                    <div key={entry.id} className="flex items-start gap-2 border-b border-cream/5 pb-1 last:border-0">
                      <span className="text-cream/45 flex-shrink-0">
                        {entry.ts.slice(11, 23)}
                      </span>
                      <span className="px-1.5 py-0.2 rounded bg-butter/20 text-butter uppercase text-[9px] font-bold flex-shrink-0">
                        {entry.category}
                      </span>
                      <span className="text-cream font-semibold flex-shrink-0">{entry.action}</span>
                      {entry.data && (
                        <span className="text-cream/75 break-all">
                          {JSON.stringify(entry.data)}
                        </span>
                      )}
                    </div>
                  ))
                )}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
