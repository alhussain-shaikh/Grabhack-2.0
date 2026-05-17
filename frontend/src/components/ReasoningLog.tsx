import { CheckCircle2, Clipboard, Download, Loader2, TerminalSquare } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import type { AnalysisRun, ReasoningStep } from '../types/api';

const SEEN_TIMELINES_KEY = 'seen-reasoning-timelines';

function loadSeenTimelineIds(): Record<string, boolean> {
  try {
    const raw = sessionStorage.getItem(SEEN_TIMELINES_KEY);
    if (!raw) return {};
    const parsed = JSON.parse(raw) as Record<string, boolean>;
    return parsed && typeof parsed === 'object' ? parsed : {};
  } catch {
    return {};
  }
}

function saveSeenTimelineId(runId: string): void {
  try {
    const current = loadSeenTimelineIds();
    current[runId] = true;
    sessionStorage.setItem(SEEN_TIMELINES_KEY, JSON.stringify(current));
  } catch {
    // Ignore storage failures; timeline still works with in-memory state.
  }
}

interface Props {
  run?: AnalysisRun;
  loading: boolean;
  onTimelineComplete?: () => void;
}

export function ReasoningLog({ run, loading, onTimelineComplete }: Props) {
  const [visibleSteps, setVisibleSteps] = useState<ReasoningStep[]>([]);
  const [seenRunIds, setSeenRunIds] = useState<Record<string, boolean>>(() => loadSeenTimelineIds());
  const payload = useMemo(() => (run ? JSON.stringify(run, null, 2) : ''), [run]);

  useEffect(() => {
    if (!run) {
      setVisibleSteps([]);
      return;
    }
    if (run.reasoning_log.length === 0) {
      setVisibleSteps([]);
      onTimelineComplete?.();
      return;
    }

    const alreadySeen = Boolean(seenRunIds[run.id]);
    if (alreadySeen) {
      setVisibleSteps(run.reasoning_log);
      onTimelineComplete?.();
      return;
    }

    setVisibleSteps([]);
    let index = 0;
    const timer = window.setInterval(() => {
      setVisibleSteps(run.reasoning_log.slice(0, index + 1));
      index += 1;
      if (index >= run.reasoning_log.length) {
        window.clearInterval(timer);
        setSeenRunIds((prev) => {
          if (prev[run.id]) return prev;
          const next = { ...prev, [run.id]: true };
          saveSeenTimelineId(run.id);
          return next;
        });
        onTimelineComplete?.();
      }
    }, 350);
    return () => window.clearInterval(timer);
  }, [run, onTimelineComplete, seenRunIds]);

  function copy() {
    if (payload) {
      void navigator.clipboard?.writeText(payload);
    }
  }

  function exportJson() {
    if (!payload) return;
    const blob = new Blob([payload], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `${run?.id ?? 'analysis'}.json`;
    link.click();
    URL.revokeObjectURL(url);
  }

  const totalSteps = run?.reasoning_log?.length ?? 0;
  const completedSteps = visibleSteps.length;
  const progress = totalSteps > 0 ? (completedSteps / totalSteps) * 100 : 0;

  return (
    <section className="panel overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/10 px-4 py-3">
        <div className="flex items-center gap-2">
          {loading ? (
            <Loader2 className="h-4 w-4 animate-spin text-blue-200" />
          ) : (
            <TerminalSquare className="h-4 w-4 text-grab-green" />
          )}
          <p className="font-mono text-[11px] uppercase tracking-[0.22em] text-zinc-400">
            Agent reasoning timeline
          </p>
          {!loading && run && (
            <span className="text-[10px] text-zinc-500">
              {completedSteps} / {totalSteps} steps
            </span>
          )}
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            disabled={!run}
            onClick={copy}
            className="rounded border border-white/10 p-2 text-zinc-300 transition hover:border-white/20 hover:bg-white/5 disabled:opacity-40"
            title="Copy reasoning JSON"
          >
            <Clipboard className="h-4 w-4" />
          </button>
          <button
            type="button"
            disabled={!run}
            onClick={exportJson}
            className="rounded border border-white/10 p-2 text-zinc-300 transition hover:border-white/20 hover:bg-white/5 disabled:opacity-40"
            title="Export reasoning JSON"
          >
            <Download className="h-4 w-4" />
          </button>
        </div>
      </div>

      {loading && (
        <div className="border-b border-white/10 px-4 py-3">
          <div className="mb-2 flex items-center justify-between gap-2">
            <span className="text-[11px] text-blue-100 font-mono">Reasoning in progress...</span>
            <span className="text-[10px] text-blue-300">{Math.round(progress)}%</span>
          </div>
          <div className="h-1.5 w-full rounded-full bg-white/10 overflow-hidden">
            <div
              className="h-full bg-gradient-to-r from-blue-500 to-blue-300 transition-all duration-300"
              style={{ width: `${progress}%` }}
            />
          </div>
        </div>
      )}

      <div className="subtle-scrollbar max-h-[420px] overflow-y-auto p-4">
        {!loading && !run && (
          <p className="text-zinc-500 font-mono text-[11px]">
            Run the agent to see step-by-step reasoning timeline.
          </p>
        )}

        {/* Timeline Container */}
        <div className="space-y-0">
          {visibleSteps.map((step, idx) => (
            <div key={step.step} className="relative">
              {/* Timeline connector */}
              {idx < visibleSteps.length - 1 && (
                <div className="absolute left-[18px] top-12 h-8 w-0.5 bg-gradient-to-b from-grab-green/50 to-transparent" />
              )}

              {/* Step item */}
              <div className="mb-6 animate-in fade-in slide-in-from-bottom-2 duration-300">
                <div className="flex gap-4">
                  {/* Timeline dot */}
                  <div className="flex flex-col items-center pt-1">
                    <div className="relative">
                      {loading && idx === visibleSteps.length - 1 ? (
                        <div className="h-9 w-9 rounded-full border-2 border-blue-400/30 border-t-blue-400 animate-spin flex items-center justify-center">
                          <div className="h-2 w-2 rounded-full bg-blue-400" />
                        </div>
                      ) : (
                        <div className="h-9 w-9 rounded-full bg-grab-green/20 border-2 border-grab-green flex items-center justify-center">
                          <CheckCircle2 className="h-5 w-5 text-grab-green" />
                        </div>
                      )}
                    </div>
                  </div>

                  {/* Step content */}
                  <div className="flex-1 pb-2">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="font-mono text-[10px] font-bold text-grab-green">
                            Step {step.step}
                          </span>
                          <span className="inline-flex items-center rounded-full bg-grab-green/15 px-2 py-0.5 text-[10px] font-semibold text-grab-green border border-grab-green/30">
                            {step.action}
                          </span>
                          <span className="text-[10px] text-blue-300 font-mono">
                            {step.tool}
                          </span>
                        </div>
                        <p className="mt-2 text-xs leading-5 text-zinc-300">
                          <span className="text-zinc-500">→ </span>
                          {step.output_summary}
                        </p>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          ))}
        </div>

        {loading && visibleSteps.length > 0 && (
          <div className="mt-4 text-[10px] text-zinc-400 font-mono">
            Executing step {Math.min(visibleSteps.length + 1, totalSteps || 7)}...
          </div>
        )}
      </div>
    </section>
  );
}

