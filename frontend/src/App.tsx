import { AlertCircle, BrainCircuit, LayoutDashboard, Loader2, Play, RefreshCcw, SlidersHorizontal, UserRoundPlus } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import type { ReactNode } from 'react';
import { ArchitectureView } from './components/ArchitectureView';
import { CandidateProfile } from './components/CandidateProfile';
import { CandidateQueue } from './components/CandidateQueue';
import { ComparePanel } from './components/ComparePanel';
import { DocsView } from './components/DocsView';
import { JobDescriptionUploadPanel } from './components/JobDescriptionUploadPanel';
import { MockWorkdayApplyView } from './components/MockWorkdayApplyView';
import { ReasoningLog } from './components/ReasoningLog';
import { RoleScorecard } from './components/RoleScorecard';
import { UploadPanel } from './components/UploadPanel';
import { VerdictPanel } from './components/VerdictPanel';
import { api } from './lib/api';
import type {
  AnalysisRun,
  Candidate,
  HealthResponse,
  Role,
  WorkdayApplication,
  WorkdayApplicationResponse
} from './types/api';

type View = 'dashboard' | 'apply' | 'architecture' | 'docs';

const RUNS_SESSION_KEY = 'analysis-runs-by-candidate-role';
const VERDICTS_SESSION_KEY = 'agent-verdicts-by-candidate-role';

function loadSessionRuns(): Record<string, AnalysisRun> {
  try {
    const raw = sessionStorage.getItem(RUNS_SESSION_KEY);
    if (!raw) return {};
    const parsed = JSON.parse(raw) as Record<string, AnalysisRun>;
    return parsed && typeof parsed === 'object' ? parsed : {};
  } catch {
    return {};
  }
}

function loadSessionVerdicts(): Record<string, AnalysisRun> {
  try {
    const raw = sessionStorage.getItem(VERDICTS_SESSION_KEY);
    if (!raw) return {};
    const parsed = JSON.parse(raw) as Record<string, AnalysisRun>;
    return parsed && typeof parsed === 'object' ? parsed : {};
  } catch {
    return {};
  }
}

export default function App() {
  const [view, setView] = useState<View>('dashboard');
  const [roles, setRoles] = useState<Role[]>([]);
  const [selectedRoleId, setSelectedRoleId] = useState<string>('');
  const [candidates, setCandidates] = useState<Candidate[]>([]);
  const [selectedId, setSelectedId] = useState<string>('');
  const [runsByCandidateRole, setRunsByCandidateRole] = useState<Record<string, AnalysisRun>>(() => loadSessionRuns());
  const [verdictsByCandidateRole, setVerdictsByCandidateRole] = useState<Record<string, AnalysisRun>>(() =>
    loadSessionVerdicts()
  );
  const [applications, setApplications] = useState<WorkdayApplication[]>([]);
  const [health, setHealth] = useState<HealthResponse>();
  const [loadingData, setLoadingData] = useState(true);
  const [running, setRunning] = useState(false);
  const [closingRole, setClosingRole] = useState(false);
  const [showCompare, setShowCompare] = useState(false);
  const [top15Only, setTop15Only] = useState(false);
  const [verdictReady, setVerdictReady] = useState(false);
  const [error, setError] = useState('');

  const openRoles = useMemo(() => roles.filter((item) => item.is_open), [roles]);
  const role = openRoles.find((item) => item.id === selectedRoleId) ?? openRoles[0] ?? roles[0];
  const selectedCandidate = useMemo(
    () => candidates.find((candidate) => candidate.id === selectedId),
    [candidates, selectedId]
  );
  const associatedRole = useMemo(() => {
    if (!selectedCandidate) return undefined;
    const candidateApps = applications
      .filter((application) => application.candidate_id === selectedCandidate.id)
      .sort((a, b) => b.submitted_at.localeCompare(a.submitted_at));
    const associatedRoleId = candidateApps[0]?.role_id;
    return roles.find((item) => item.id === associatedRoleId);
  }, [applications, roles, selectedCandidate]);
  const runKey = selectedCandidate && role ? `${selectedCandidate.id}:${role.id}` : '';
  const currentRun = runKey ? runsByCandidateRole[runKey] : undefined;
  const currentVerdictRun = runKey ? currentRun ?? verdictsByCandidateRole[runKey] : undefined;
  const runsForSelectedRole = useMemo(() => {
    if (!role) return {};
    return candidates.reduce<Record<string, AnalysisRun>>((acc, candidate) => {
      const run = runsByCandidateRole[`${candidate.id}:${role.id}`];
      if (run) acc[candidate.id] = run;
      return acc;
    }, {});
  }, [candidates, role, runsByCandidateRole]);

  const roleScopedCandidates = useMemo(() => {
    if (!selectedRoleId) return candidates;

    const appliedCandidateIds = new Set(
      applications
        .filter((application) => application.role_id === selectedRoleId)
        .map((application) => application.candidate_id)
    );

    return candidates.filter((candidate) => {
      if (candidate.source_type !== 'workday') return true;
      return appliedCandidateIds.has(candidate.id);
    });
  }, [applications, candidates, selectedRoleId]);

  const displayCandidates = useMemo(() => {
    const roleRuns = runsForSelectedRole;
    const isReferral = (candidate: Candidate) =>
      Boolean(candidate.is_referral) || candidate.tags.some((tag) => /referr?al|referred/i.test(tag));

    const base = top15Only
      ? roleScopedCandidates.filter((candidate) => roleRuns[candidate.id]?.shortlisted)
      : [...roleScopedCandidates];

    base.sort((a, b) => {
      const aReferral = isReferral(a) ? 1 : 0;
      const bReferral = isReferral(b) ? 1 : 0;
      if (aReferral !== bReferral) return bReferral - aReferral;

      const aRun = roleRuns[a.id];
      const bRun = roleRuns[b.id];
      const aScore = aRun?.final_score ?? -1;
      const bScore = bRun?.final_score ?? -1;
      if (aScore !== bScore) return bScore - aScore;

      return a.name.localeCompare(b.name);
    });

    return base;
  }, [roleScopedCandidates, runsForSelectedRole, top15Only]);

  useEffect(() => {
    if (!displayCandidates.length) {
      setSelectedId('');
      return;
    }
    if (!displayCandidates.some((candidate) => candidate.id === selectedId)) {
      setSelectedId(displayCandidates[0].id);
    }
  }, [displayCandidates, selectedId]);

  async function loadData() {
    setLoadingData(true);
    setError('');
    try {
      const [nextHealth, nextRoles, nextCandidates, nextApplications] = await Promise.all([
        api.health(),
        api.roles(),
        api.candidates(),
        api.workdayApplications()
      ]);
      setHealth(nextHealth);
      setRoles(nextRoles);
      setCandidates(nextCandidates);
      setApplications(nextApplications);
      setSelectedId((existing) =>
        nextCandidates.some((candidate) => candidate.id === existing)
          ? existing
          : nextCandidates[0]?.id || ''
      );
      setSelectedRoleId((existing) =>
        nextRoles.some((item) => item.id === existing && item.is_open)
          ? existing
          : nextRoles.find((item) => item.is_open)?.id || ''
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load app data.');
    } finally {
      setLoadingData(false);
    }
  }

  useEffect(() => {
    void loadData();
  }, []);

  useEffect(() => {
    try {
      sessionStorage.setItem(RUNS_SESSION_KEY, JSON.stringify(runsByCandidateRole));
    } catch {
      // Ignore session storage failures and keep in-memory state.
    }
  }, [runsByCandidateRole]);

  useEffect(() => {
    try {
      sessionStorage.setItem(VERDICTS_SESSION_KEY, JSON.stringify(verdictsByCandidateRole));
    } catch {
      // Ignore session storage failures and keep in-memory state.
    }
  }, [verdictsByCandidateRole]);

  useEffect(() => {
    setVerdictReady(false);
  }, [currentRun?.id]);

  async function runAnalysis() {
    if (!selectedCandidate || !role) return;
    if (!role.is_open) {
      setError('Role is filled and closed for analysis.');
      return;
    }
    setRunning(true);
    setVerdictReady(false);
    setError('');
    try {
      const run = await api.runAnalysis(selectedCandidate.id, role.id);
      const runCacheKey = `${selectedCandidate.id}:${role.id}`;
      setRunsByCandidateRole((prev) => ({ ...prev, [runCacheKey]: run }));
      setVerdictsByCandidateRole((prev) => ({ ...prev, [runCacheKey]: run }));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Analysis failed.');
    } finally {
      setRunning(false);
    }
  }

  async function addUploadedCandidate(candidate: Candidate) {
    setCandidates((prev) => [candidate, ...prev.filter((item) => item.id !== candidate.id)]);
    setSelectedId(candidate.id);
    setView('dashboard');
    setError('');
  }

  function addUploadedRole(role: Role) {
    setRoles((prev) => [role, ...prev.filter((item) => item.id !== role.id)]);
    setSelectedRoleId(role.id);
    setView('dashboard');
  }

  function handleWorkdaySubmitted(response: WorkdayApplicationResponse) {
    setRoles((prev) => [response.role, ...prev.filter((item) => item.id !== response.role.id)]);
    setCandidates((prev) => [
      response.candidate,
      ...prev.filter((item) => item.id !== response.candidate.id)
    ]);
    setApplications((prev) => [response.application, ...prev.filter((item) => item.id !== response.application.id)]);
    setSelectedRoleId(response.role.id);
    setSelectedId(response.candidate.id);
    if (response.analysis_run) {
      const runCacheKey = `${response.candidate.id}:${response.role.id}`;
      setRunsByCandidateRole((prev) => ({
        ...prev,
        [runCacheKey]: response.analysis_run as AnalysisRun
      }));
      setVerdictsByCandidateRole((prev) => ({
        ...prev,
        [runCacheKey]: response.analysis_run as AnalysisRun
      }));
    }
  }

  async function handleCloseRole(roleId: string, purgeApplicants: boolean) {
    const roleToClose = roles.find((item) => item.id === roleId);
    if (!roleToClose) return;
    const confirmed = window.confirm(
      `Mark "${roleToClose.title}" as filled?${
        purgeApplicants ? ' Existing Workday applicants for this role will be removed.' : ''
      }`
    );
    if (!confirmed) return;

    setClosingRole(true);
    setError('');
    try {
      await api.closeRole(roleId, purgeApplicants);
      await loadData();
      setRunsByCandidateRole((prev) => {
        const next: Record<string, AnalysisRun> = {};
        for (const [key, run] of Object.entries(prev)) {
          if (run.role_id !== roleId) {
            next[key] = run;
          }
        }
        return next;
      });
      setVerdictsByCandidateRole((prev) => {
        const next: Record<string, AnalysisRun> = {};
        for (const [key, run] of Object.entries(prev)) {
          if (run.role_id !== roleId) {
            next[key] = run;
          }
        }
        return next;
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not close role.');
    } finally {
      setClosingRole(false);
    }
  }

  async function handleDeleteCandidate(candidateId: string) {
    const candidateToDelete = candidates.find((item) => item.id === candidateId);
    if (!candidateToDelete) return;
    const confirmed = window.confirm(`Remove "${candidateToDelete.name}" from the queue?`);
    if (!confirmed) return;

    setError('');
    try {
      await api.deleteCandidate(candidateId);
      setCandidates((prev) => prev.filter((item) => item.id !== candidateId));
      if (selectedId === candidateId) {
        setSelectedId(candidates.find((item) => item.id !== candidateId)?.id || '');
      }
      setRunsByCandidateRole((prev) => {
        const next: Record<string, AnalysisRun> = {};
        for (const [key, run] of Object.entries(prev)) {
          if (run.candidate_id !== candidateId) {
            next[key] = run;
          }
        }
        return next;
      });
      setVerdictsByCandidateRole((prev) => {
        const next: Record<string, AnalysisRun> = {};
        for (const [key, run] of Object.entries(prev)) {
          if (run.candidate_id !== candidateId) {
            next[key] = run;
          }
        }
        return next;
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not delete candidate.');
    }
  }

  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-20 border-b border-white/10 bg-ink-950/95 backdrop-blur">
        <div className="mx-auto flex max-w-[1600px] flex-wrap items-center justify-between gap-3 px-4 py-3">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-md border border-grab-green/30 bg-grab-green/10">
              <BrainCircuit className="h-5 w-5 text-grab-green" />
            </div>
            <div>
              <h1 className="text-base font-semibold text-zinc-50">
                A-Player Identification Agent
              </h1>
              <p className="font-mono text-[10px] uppercase tracking-[0.2em] text-zinc-500">
                Grab hackathon prototype
              </p>
            </div>
          </div>
          <nav className="flex items-center gap-2">
            <TabButton active={view === 'dashboard'} onClick={() => setView('dashboard')}>
              <LayoutDashboard className="h-4 w-4" />
              Dashboard
            </TabButton>
            <TabButton active={view === 'apply'} onClick={() => setView('apply')}>
              <UserRoundPlus className="h-4 w-4" />
              Mock Workday
            </TabButton>
            <TabButton active={view === 'architecture'} onClick={() => setView('architecture')}>
              <BrainCircuit className="h-4 w-4" />
              Architecture
            </TabButton>
            <TabButton active={view === 'docs'} onClick={() => setView('docs')}>
              Docs
            </TabButton>
          </nav>
        </div>
      </header>

      <main className="mx-auto max-w-[1600px] px-4 py-4">
        {error && (
          <div className="mb-4 flex items-start gap-2 rounded-md border border-red-300/30 bg-red-300/10 p-3 text-sm text-red-100">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {loadingData ? (
          <div className="panel flex min-h-[420px] items-center justify-center gap-3 text-sm text-zinc-300">
            <Loader2 className="h-5 w-5 animate-spin text-grab-green" />
            Loading agent workspace...
          </div>
        ) : view === 'dashboard' ? (
          <>
            <div className="grid gap-4 xl:grid-cols-[320px_1fr_520px]">
            <div className="space-y-4">
              <CandidateQueue
                candidates={displayCandidates}
                roles={openRoles}
                selectedRoleId={selectedRoleId}
                onRoleChange={setSelectedRoleId}
                top15Only={top15Only}
                onTop15OnlyChange={setTop15Only}
                selectedId={selectedId}
                runsByCandidate={runsForSelectedRole}
                onSelect={(candidate) => setSelectedId(candidate.id)}
                onDelete={handleDeleteCandidate}
              />
              <JobDescriptionUploadPanel onUploaded={addUploadedRole} />
              <UploadPanel onUploaded={addUploadedCandidate} />
            </div>

            <div className="space-y-4">
              <RoleScorecard
                roles={roles}
                role={role}
                associatedRole={associatedRole}
                health={health}
                onRoleChange={setSelectedRoleId}
                onCloseRole={handleCloseRole}
                closingRole={closingRole}
              />
              <CandidateProfile candidate={selectedCandidate} roleId={selectedRoleId} />
            </div>

            <div className="space-y-4">
              <section className="panel p-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <p className="font-mono text-[11px] uppercase tracking-[0.22em] text-zinc-500">
                      Agent control
                    </p>
                    <p className="mt-2 text-sm text-zinc-300">
                      Analyze {selectedCandidate?.name ?? 'selected candidate'} against{' '}
                      {role?.title ?? 'the selected role'}.
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => setShowCompare(true)}
                      className="inline-flex items-center gap-1.5 rounded border border-white/10 px-2.5 py-1.5 text-xs text-zinc-300 transition hover:border-white/20 hover:bg-white/5"
                      title="Compare analyzed candidates"
                    >
                      <SlidersHorizontal className="h-3.5 w-3.5" />
                      Compare
                    </button>
                    <button
                      type="button"
                      onClick={loadData}
                      className="rounded border border-white/10 p-2 text-zinc-300 transition hover:border-white/20 hover:bg-white/5"
                      title="Refresh data"
                    >
                      <RefreshCcw className="h-4 w-4" />
                    </button>
                  </div>
                </div>
                <button
                  type="button"
                  disabled={!selectedCandidate || running || !role?.is_open}
                  onClick={runAnalysis}
                  className="mt-4 inline-flex w-full items-center justify-center gap-2 rounded-md bg-grab-green px-4 py-3 text-sm font-semibold text-black transition hover:bg-emerald-400 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {running ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
                  Run agent analysis
                </button>
                <div className="mt-3 flex flex-wrap gap-2 font-mono text-[10px] uppercase tracking-[0.16em] text-zinc-500">
                  <span>Mode: {currentRun?.model_mode ?? 'ready'}</span>
                  <span>LLM: {health?.llm_provider ?? 'unknown'}</span>
                  <span>{health?.llm_configured ? 'LLM configured' : 'fallback ready'}</span>
                  <span>Mock data: {health?.mock_data ? 'yes' : 'no'}</span>
                </div>
              </section>
              <ReasoningLog
                run={currentVerdictRun}
                loading={running}
                onTimelineComplete={() => setVerdictReady(true)}
              />
              {!running && verdictReady && <VerdictPanel run={currentVerdictRun} />}
              {!running && currentVerdictRun && !verdictReady && (
                <section className="panel p-4 text-sm text-zinc-400">
                  Final verdict will appear after the reasoning timeline completes.
                </section>
              )}
            </div>
            </div>

            {showCompare && (
              <ComparePanel
                role={role}
                candidates={candidates}
                runsByCandidate={runsForSelectedRole}
                onClose={() => setShowCompare(false)}
              />
            )}
          </>
        ) : view === 'apply' ? (
          <MockWorkdayApplyView
            roles={openRoles}
            selectedRoleId={selectedRoleId}
            onSubmitted={(response) => {
              handleWorkdaySubmitted(response);
              setView('dashboard');
            }}
          />
        ) : view === 'architecture' ? (
          <ArchitectureView />
        ) : (
          <DocsView />
        )}
      </main>
    </div>
  );
}

function TabButton({
  active,
  onClick,
  children
}: {
  active: boolean;
  onClick: () => void;
  children: ReactNode;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`inline-flex items-center gap-2 rounded-md border px-3 py-2 text-sm transition ${
        active
          ? 'border-grab-green/50 bg-grab-green/10 text-grab-green'
          : 'border-white/10 bg-white/[0.03] text-zinc-300 hover:border-white/20 hover:bg-white/5'
      }`}
    >
      {children}
    </button>
  );
}
