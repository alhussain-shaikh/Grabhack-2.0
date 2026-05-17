import { BriefcaseBusiness, CheckCircle2, Clock3, UploadCloud, X } from 'lucide-react';
import type { AnalysisRun, Candidate, Role } from '../types/api';

interface Props {
  candidates: Candidate[];
  roles: Role[];
  selectedRoleId: string;
  onRoleChange: (roleId: string) => void;
  top15Only: boolean;
  onTop15OnlyChange: (value: boolean) => void;
  selectedId?: string;
  runsByCandidate: Record<string, AnalysisRun>;
  onSelect: (candidate: Candidate) => void;
  onDelete: (candidateId: string) => Promise<void>;
}

function scoreTone(score?: number) {
  if (score === undefined) return 'border-white/10 bg-white/5 text-zinc-400';
  if (score >= 85) return 'border-grab-green/40 bg-grab-green/10 text-grab-green';
  if (score >= 65) return 'border-amber-400/40 bg-amber-400/10 text-amber-300';
  return 'border-red-400/40 bg-red-400/10 text-red-300';
}

export function CandidateQueue({
  candidates,
  roles,
  selectedRoleId,
  onRoleChange,
  top15Only,
  onTop15OnlyChange,
  selectedId,
  runsByCandidate,
  onSelect,
  onDelete
}: Props) {
  return (
    <section className="panel flex min-h-0 flex-col overflow-hidden">
      <div className="border-b border-white/10 px-4 py-3 min-w-0">
        <div className="flex min-w-0 flex-wrap items-center justify-between gap-2">
          <p className="font-mono text-[11px] uppercase tracking-[0.22em] text-zinc-500">
            Candidate queue
          </p>
          <span className="rounded border border-grab-green/30 bg-grab-green/10 px-2 py-0.5 font-mono text-[10px] uppercase tracking-[0.14em] text-grab-green">
            Referral prioritized
          </span>
        </div>
        <div className="mt-3 grid gap-2 min-w-0">
          <label className="font-mono text-[10px] uppercase tracking-[0.16em] text-zinc-500">
            Filter role
          </label>
          <select
            value={selectedRoleId}
            onChange={(e) => onRoleChange(e.target.value)}
            className="w-full min-w-0 max-w-full rounded-md border border-white/10 bg-ink-900 px-2.5 py-2 text-sm text-zinc-200 outline-none transition focus:border-grab-green/60"
          >
            {roles.map((role) => (
              <option key={role.id} value={role.id}>
                {role.title}
              </option>
            ))}
          </select>
          <label className="mt-1 inline-flex items-center gap-2 text-xs text-zinc-300">
            <input
              type="checkbox"
              checked={top15Only}
              onChange={(e) => onTop15OnlyChange(e.target.checked)}
              className="h-4 w-4 rounded border-white/20 bg-ink-900 text-grab-green"
            />
            Show only top 15% shortlisted for selected role
          </label>
        </div>
      </div>
      <div className="subtle-scrollbar flex max-h-[520px] flex-col gap-2 overflow-y-auto p-3">
        {!candidates.length && (
          <div className="rounded-md border border-white/10 bg-ink-900 p-3 text-xs text-zinc-400">
            No candidates match the current filters.
          </div>
        )}
        {candidates.map((candidate) => {
          const run = runsByCandidate[candidate.id];
          const isReferral =
            Boolean(candidate.is_referral) ||
            candidate.tags.some((tag) => /referr?al|referred/i.test(tag));
          const selected = selectedId === candidate.id;
          return (
            <div
              key={candidate.id}
              className={`group relative rounded-md border p-3 transition ${
                selected
                  ? 'border-grab-green bg-grab-green/10'
                  : 'border-white/10 bg-ink-850 hover:border-white/20 hover:bg-ink-800'
              }`}
            >
              <button
                type="button"
                onClick={() => onSelect(candidate)}
                className="w-full text-left"
              >
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <h3 className="text-sm font-semibold text-zinc-50">{candidate.name}</h3>
                    <p className="mt-1 line-clamp-2 text-xs text-zinc-400">
                      {candidate.current_role}
                    </p>
                    {isReferral && (
                      <span className="mt-2 inline-flex items-center rounded-full border border-blue-300/40 bg-blue-300/10 px-2 py-0.5 font-mono text-[10px] uppercase tracking-[0.14em] text-blue-200">
                        Referral
                      </span>
                    )}
                    {run?.shortlisted && (
                      <span className="mt-2 inline-flex items-center rounded-full border border-grab-green/40 bg-grab-green/15 px-2 py-0.5 font-mono text-[10px] uppercase tracking-[0.14em] text-grab-green">
                        Top {run.shortlist_target_percent}%
                      </span>
                    )}
                  </div>
                  <span
                    className={`rounded-full border px-2 py-1 font-mono text-[11px] ${scoreTone(
                      run?.final_score
                    )}`}
                  >
                    {run ? run.final_score : '--'}
                  </span>
                </div>
                <div className="mt-3 flex flex-wrap gap-1.5">
                  {candidate.tags.slice(0, 4).map((tag) => (
                    <span
                      key={tag}
                      className="rounded border border-white/10 bg-white/5 px-2 py-0.5 font-mono text-[10px] text-zinc-400"
                    >
                      {tag}
                    </span>
                  ))}
                </div>
                <div className="mt-3 flex items-center gap-2 font-mono text-[10px] uppercase tracking-[0.16em] text-zinc-500">
                  {candidate.source_type === 'workday' ? (
                    <BriefcaseBusiness className="h-3.5 w-3.5 text-grab-green" />
                  ) : candidate.source_type === 'uploaded' ? (
                    <UploadCloud className="h-3.5 w-3.5 text-blue-300" />
                  ) : run ? (
                    <CheckCircle2 className="h-3.5 w-3.5 text-grab-green" />
                  ) : (
                    <Clock3 className="h-3.5 w-3.5" />
                  )}
                  {candidate.source_type === 'workday'
                    ? run
                      ? 'Workday / auto-analyzed'
                      : 'Workday'
                    : candidate.source_type === 'uploaded'
                      ? 'Uploaded'
                      : run
                        ? 'Analyzed'
                        : 'Ready'}
                </div>
              </button>
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  void onDelete(candidate.id);
                }}
                className="absolute right-2 top-2 rounded p-1 text-zinc-400 opacity-0 transition hover:bg-red-500/20 hover:text-red-300 group-hover:opacity-100"
                title="Remove candidate"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
          );
        })}
      </div>
    </section>
  );
}
