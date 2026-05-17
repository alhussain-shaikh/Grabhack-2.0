import { CheckCircle2, FileUp, Loader2, Send, UserRound } from 'lucide-react';
import { useEffect } from 'react';
import { useState } from 'react';
import { api } from '../lib/api';
import type { Role, WorkdayApplicationResponse } from '../types/api';

interface Props {
  roles: Role[];
  selectedRoleId?: string;
  onSubmitted: (response: WorkdayApplicationResponse) => void;
}

const ACCEPTED_EXTENSIONS = ['.txt', '.md', '.pdf'];
const MAX_UPLOAD_BYTES = 5 * 1024 * 1024;

function validateFile(file: File): string {
  const name = file.name.toLowerCase();
  const hasAllowedExtension = ACCEPTED_EXTENSIONS.some((ext) => name.endsWith(ext));
  if (!hasAllowedExtension) {
    return 'Upload a .txt, .md, or .pdf resume.';
  }
  if (file.size > MAX_UPLOAD_BYTES) {
    return 'File is too large. Keep uploads below 5MB for demo stability.';
  }
  return '';
}

function isValidEmail(value: string): boolean {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value.trim());
}

export function MockWorkdayApplyView({ roles, selectedRoleId, onSubmitted }: Props) {
  const [roleId, setRoleId] = useState(selectedRoleId ?? roles[0]?.id ?? '');
  const [candidateName, setCandidateName] = useState('Maya Lim');
  const [candidateEmail, setCandidateEmail] = useState('maya.lim@example.com');
  const [candidatePhone, setCandidatePhone] = useState('+65 8123 4567');
  const [isReferral, setIsReferral] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [submitted, setSubmitted] = useState<WorkdayApplicationResponse | null>(null);

  useEffect(() => {
    const hasCurrent = roles.some((role) => role.id === roleId);
    const preferred = selectedRoleId && roles.some((role) => role.id === selectedRoleId)
      ? selectedRoleId
      : roles[0]?.id ?? '';

    if (!hasCurrent || (selectedRoleId && selectedRoleId !== roleId && preferred === selectedRoleId)) {
      setRoleId(preferred);
    }
  }, [roles, selectedRoleId, roleId]);

  async function submit() {
    if (!file || !roleId || !candidateName.trim() || !candidateEmail.trim()) return;
    if (!isValidEmail(candidateEmail)) {
      setError('Enter a valid email address.');
      return;
    }
    const validationError = validateFile(file);
    if (validationError) {
      setError(validationError);
      return;
    }
    setLoading(true);
    setError('');
    try {
      const response = await api.submitWorkdayApplication(
        roleId,
        candidateName,
        candidateEmail,
        candidatePhone,
        file,
        isReferral
      );
      setSubmitted(response);
      onSubmitted(response);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Application submission failed.');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="grid gap-4 xl:grid-cols-[1fr_420px]">
      <section className="panel p-5">
        <p className="font-mono text-[11px] uppercase tracking-[0.22em] text-zinc-500">
          Mock Workday apply
        </p>
        <h2 className="mt-2 text-2xl font-semibold text-zinc-50">
          Candidate application event
        </h2>
        <p className="mt-3 max-w-3xl text-sm leading-6 text-zinc-300">
          This page simulates a candidate applying through Workday. Submission creates a
          candidate, stores an application record, and automatically runs the A-Player
          agent against the selected job.
        </p>

        <div className="mt-6 grid gap-4 md:grid-cols-2">
          <label className="block">
            <span className="font-mono text-[11px] uppercase tracking-[0.18em] text-zinc-500">
              Job
            </span>
            <select
              value={roleId}
              onChange={(event) => setRoleId(event.target.value)}
              disabled={!roles.length}
              className="mt-2 w-full rounded-md border border-white/10 bg-ink-850 px-3 py-3 text-sm text-zinc-100 outline-none focus:border-grab-green/70"
            >
              {!roles.length && (
                <option value="" className="bg-ink-900">
                  No open roles available
                </option>
              )}
              {roles.map((role) => (
                <option key={role.id} value={role.id} className="bg-ink-900">
                  {role.title} / {role.level}
                </option>
              ))}
            </select>
          </label>

          <label className="block">
            <span className="font-mono text-[11px] uppercase tracking-[0.18em] text-zinc-500">
              Candidate name
            </span>
            <input
              value={candidateName}
              onChange={(event) => setCandidateName(event.target.value)}
              className="mt-2 w-full rounded-md border border-white/10 bg-ink-850 px-3 py-3 text-sm text-zinc-100 outline-none focus:border-grab-green/70"
            />
          </label>

          <label className="block">
            <span className="font-mono text-[11px] uppercase tracking-[0.18em] text-zinc-500">
              Email
            </span>
            <input
              type="email"
              value={candidateEmail}
              onChange={(event) => setCandidateEmail(event.target.value)}
              className="mt-2 w-full rounded-md border border-white/10 bg-ink-850 px-3 py-3 text-sm text-zinc-100 outline-none focus:border-grab-green/70"
            />
          </label>

          <label className="block">
            <span className="font-mono text-[11px] uppercase tracking-[0.18em] text-zinc-500">
              Phone
            </span>
            <input
              value={candidatePhone}
              onChange={(event) => setCandidatePhone(event.target.value)}
              className="mt-2 w-full rounded-md border border-white/10 bg-ink-850 px-3 py-3 text-sm text-zinc-100 outline-none focus:border-grab-green/70"
            />
          </label>
        </div>

        <label className="mt-5 flex cursor-pointer flex-col items-center justify-center rounded-md border border-dashed border-white/20 bg-white/[0.03] px-4 py-8 text-center transition hover:border-grab-green/60 hover:bg-grab-green/5">
          <FileUp className="h-7 w-7 text-grab-green" />
          <span className="mt-2 text-sm text-zinc-200">
            {file ? file.name : 'Upload resume used in Workday application'}
          </span>
          <span className="mt-1 text-xs text-zinc-500">Use .txt, .md, or .pdf for the demo.</span>
          <input
            className="hidden"
            type="file"
            accept=".txt,.md,.pdf"
            onChange={(event) => {
              const next = event.target.files?.[0] ?? null;
              setFile(next);
              setError(next ? validateFile(next) : '');
            }}
          />
        </label>

        <label className="mt-4 inline-flex items-center gap-2 text-sm text-zinc-300">
          <input
            type="checkbox"
            checked={isReferral}
            onChange={(event) => setIsReferral(event.target.checked)}
            className="h-4 w-4 rounded border-white/20 bg-ink-900 text-grab-green"
          />
          Mark this application as referral
        </label>

        {error && (
          <p className="mt-4 rounded-md border border-red-300/30 bg-red-300/10 p-3 text-sm text-red-100">
            {error}
          </p>
        )}

        {!roles.length && (
          <p className="mt-4 rounded-md border border-amber-300/30 bg-amber-300/10 p-3 text-sm text-amber-100">
            All roles are currently marked as filled. Re-open or upload a new role to submit applications.
          </p>
        )}

        <button
          type="button"
          disabled={!roles.length || !file || !roleId || !candidateName.trim() || !candidateEmail.trim() || loading}
          onClick={submit}
          className="mt-5 inline-flex w-full items-center justify-center gap-2 rounded-md bg-grab-green px-4 py-3 text-sm font-semibold text-black transition hover:bg-emerald-400 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
          Submit application and auto-analyze
        </button>
      </section>

      <section className="panel p-5">
        <p className="font-mono text-[11px] uppercase tracking-[0.22em] text-zinc-500">
          Application status
        </p>
        {!submitted ? (
          <div className="mt-5 rounded-md border border-white/10 bg-white/[0.03] p-4">
            <UserRound className="h-6 w-6 text-blue-200" />
            <p className="mt-3 text-sm leading-6 text-zinc-300">
              Submit a mock application to create a candidate and run the agent automatically.
            </p>
          </div>
        ) : (
          <div className="mt-5 space-y-3">
            <div className="rounded-md border border-grab-green/30 bg-grab-green/10 p-4">
              <div className="flex items-center gap-2 text-sm font-semibold text-grab-green">
                <CheckCircle2 className="h-4 w-4" />
                {submitted.application.status}
              </div>
              <p className="mt-2 font-mono text-xs text-zinc-400">
                {submitted.application.id}
              </p>
            </div>
            <div className="rounded-md border border-white/10 bg-black/20 p-4 text-sm leading-6 text-zinc-300">
              <p>
                Candidate: <span className="text-zinc-50">{submitted.candidate.name}</span>
              </p>
              <p>
                Role: <span className="text-zinc-50">{submitted.role.title}</span>
              </p>
              <p>
                Verdict:{' '}
                <span className="text-zinc-50">
                  {submitted.analysis_run?.verdict ?? 'Analysis unavailable'}
                </span>
              </p>
              <p>
                Score:{' '}
                <span className="text-zinc-50">
                  {submitted.analysis_run ? `${submitted.analysis_run.final_score}/100` : '--'}
                </span>
              </p>
            </div>
          </div>
        )}
      </section>
    </div>
  );
}

