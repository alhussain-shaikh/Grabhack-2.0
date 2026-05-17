import { AlertTriangle, CheckCircle2, ListChecks, ShieldCheck } from 'lucide-react';
import type { AnalysisRun } from '../types/api';

interface Props {
  run?: AnalysisRun;
}

function verdictTone(verdict: string) {
  if (verdict === 'A-Player') return 'text-grab-green border-grab-green/40 bg-grab-green/10';
  if (verdict === 'Strong Maybe') return 'text-amber-200 border-amber-300/40 bg-amber-300/10';
  return 'text-red-200 border-red-300/40 bg-red-300/10';
}

function extractExperienceMatch(criteria: string[]): string {
  const exp = criteria.find((c) => c.includes('experience_match'));
  if (!exp) return '';
  // Extract: "experience_match: pass/fail (X.Xy/X.Xy)"
  const match = exp.match(/experience_match:\s+(pass|fail)\s+\(([^)]+)\)/i);
  return match ? `${match[1].toUpperCase()} ${match[2]}` : '';
}

function extractTechStackMatch(criteria: string[]): string {
  const tech = criteria.find((c) => c.includes('tech_stack_match'));
  if (!tech) return '';
  // Extract: "tech_stack_match: pass/fail (X/Y)"
  const match = tech.match(/tech_stack_match:\s+(pass|fail)\s+\((\d+\/\d+)\)/i);
  return match ? `${match[2]} matched` : '';
}

export function VerdictPanel({ run }: Props) {
  if (!run) return null;

  const trajectoryDim = run.dimensions.find((d) => d.name.toLowerCase() === 'trajectory');
  const experiencePassing = (trajectoryDim?.score ?? 0) >= 65;
  const expMatch = extractExperienceMatch(run.shortlist_criteria);
  const techMatch = extractTechStackMatch(run.shortlist_criteria);
  const isTop15 = run.shortlist_percentile >= 85;

  return (
    <section className={`panel border ${verdictTone(run.verdict)} p-4`}>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="max-w-3xl">
          <p className="font-mono text-[11px] uppercase tracking-[0.22em] opacity-70">
            Agent verdict
          </p>
          <h2 className="mt-2 text-2xl font-semibold">{run.verdict}</h2>
          <div className="flex flex-wrap items-center gap-2 mt-3 mb-3">
            <span className={`inline-block rounded-full px-3 py-1 text-[10px] font-semibold uppercase tracking-wider ${run.shortlisted ? 'bg-grab-green/20 text-grab-green' : 'bg-red-500/20 text-red-200'}`}>
              {run.shortlisted ? '✓ Shortlisted' : '✗ Not Shortlisted'}
            </span>
            {isTop15 && (
              <span className="inline-block rounded-full bg-purple-500/20 px-3 py-1 text-[10px] font-semibold uppercase tracking-wider text-purple-200">
                ⭐ Top 15%
              </span>
            )}
            {experiencePassing && (
              <span className="inline-block rounded-full bg-blue-500/20 px-3 py-1 text-[10px] font-semibold uppercase tracking-wider text-blue-200">
                ✓ Experience Verified
              </span>
            )}
            {expMatch && (
              <span className="inline-block rounded-full bg-cyan-500/20 px-3 py-1 text-[10px] font-semibold uppercase tracking-wider text-cyan-200">
                {expMatch}
              </span>
            )}
            {techMatch && (
              <span className="inline-block rounded-full bg-indigo-500/20 px-3 py-1 text-[10px] font-semibold uppercase tracking-wider text-indigo-200">
                {techMatch}
              </span>
            )}
          </div>
          <p className="mt-2 text-sm leading-6 text-zinc-200">{run.rationale}</p>
        </div>
        <div className="flex h-24 w-24 shrink-0 items-center justify-center rounded-full border border-current bg-black/30">
          <div className="text-center">
            <p className="font-mono text-3xl font-semibold">{run.final_score}</p>
            <p className="font-mono text-[10px] uppercase tracking-[0.18em] opacity-60">score</p>
          </div>
        </div>
      </div>

      <div className="mt-5 grid gap-3 lg:grid-cols-2">
        {run.dimensions.map((dimension) => {
          const color =
            dimension.score >= 85
              ? 'bg-grab-green'
              : dimension.score >= 65
                ? 'bg-amber-300'
                : 'bg-red-300';
          return (
            <div key={dimension.name} className="rounded-md border border-white/10 bg-black/20 p-3">
              <div className="flex items-center justify-between gap-3">
                <h3 className="text-sm font-semibold text-zinc-100">{dimension.name}</h3>
                <span className="font-mono text-sm text-zinc-200">
                  {dimension.score}
                  <span className="text-xs text-zinc-500"> / {dimension.weight}%</span>
                </span>
              </div>
              <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-white/10">
                <div className={`h-full rounded-full ${color}`} style={{ width: `${dimension.score}%` }} />
              </div>
              <p className="mt-3 text-xs leading-5 text-zinc-400">{dimension.evidence[0]}</p>
              <p className="mt-2 flex gap-2 text-xs leading-5 text-zinc-500">
                <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-200" />
                {dimension.risk}
              </p>
            </div>
          );
        })}
      </div>

      <div className="mt-5 grid gap-3 lg:grid-cols-3">
        <div className="rounded-md border border-white/10 bg-black/20 p-3">
          <h3 className="flex items-center gap-2 text-sm font-semibold text-zinc-100">
            <ListChecks className="h-4 w-4 text-grab-green" />
            Next steps
          </h3>
          <ul className="mt-3 space-y-2 text-xs leading-5 text-zinc-300">
            {run.next_steps.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </div>
        <div className="rounded-md border border-white/10 bg-black/20 p-3">
          <h3 className="flex items-center gap-2 text-sm font-semibold text-zinc-100">
            <CheckCircle2 className="h-4 w-4 text-blue-200" />
            Similar patterns
          </h3>
          <ul className="mt-3 space-y-2 text-xs leading-5 text-zinc-300">
            {run.similar_profiles.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </div>
        <div className="rounded-md border border-white/10 bg-black/20 p-3">
          <h3 className="flex items-center gap-2 text-sm font-semibold text-zinc-100">
            <ShieldCheck className="h-4 w-4 text-amber-200" />
            Guardrails
          </h3>
          <ul className="mt-3 space-y-2 text-xs leading-5 text-zinc-300">
            {run.guardrails.slice(0, 3).map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </div>
      </div>
    </section>
  );
}

