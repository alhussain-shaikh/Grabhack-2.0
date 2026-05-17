import { Activity, Database, ListFilter, ShieldCheck } from 'lucide-react';
import type { HealthResponse, Role } from '../types/api';

interface Props {
  roles: Role[];
  role?: Role;
  associatedRole?: Role;
  health?: HealthResponse;
  onRoleChange: (roleId: string) => void;
  onCloseRole: (roleId: string, purgeApplicants: boolean) => void;
  closingRole: boolean;
}

export function RoleScorecard({ roles, role, associatedRole, health, onRoleChange, onCloseRole, closingRole }: Props) {
  if (!role) {
    return (
      <section className="panel p-4 text-sm text-zinc-400">
        Loading role scorecard...
      </section>
    );
  }

  return (
    <section className="panel p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="font-mono text-[11px] uppercase tracking-[0.22em] text-zinc-500">
            Open role
          </p>
          <h2 className="mt-2 text-xl font-semibold text-zinc-50">{role.title}</h2>
          <p className="mt-1 text-sm text-zinc-400">
            {role.department} / {role.location} / {role.level}
          </p>
          {associatedRole && (
            <p className="mt-2 inline-flex items-center gap-2 rounded-md border border-blue-300/30 bg-blue-300/10 px-2.5 py-1 text-xs text-blue-100">
              Applied role: {associatedRole.title}
              {associatedRole.id !== role.id ? (
                <span className="rounded bg-blue-300/20 px-1.5 py-0.5 font-mono text-[10px] text-blue-200">
                  viewing different role
                </span>
              ) : null}
            </p>
          )}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <label className="inline-flex items-center gap-2 rounded-md border border-white/10 bg-white/[0.03] px-3 py-2 text-sm text-zinc-200">
            <ListFilter className="h-4 w-4 text-grab-green" />
            <select
              value={role.id}
              onChange={(event) => onRoleChange(event.target.value)}
              className="max-w-[260px] bg-transparent text-sm text-zinc-100 outline-none"
            >
              {roles.filter((item) => item.is_open).map((item) => (
                <option key={item.id} value={item.id} className="bg-ink-900 text-zinc-100">
                  {item.title}
                </option>
              ))}
            </select>
          </label>
          <span className="inline-flex items-center gap-1.5 rounded-full border border-grab-green/30 bg-grab-green/10 px-3 py-1 font-mono text-[11px] text-grab-green">
            <Activity className="h-3.5 w-3.5" />
            {role.source_type === 'uploaded' ? 'Uploaded JD' : 'Seeded'}
          </span>
          <span
            className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 font-mono text-[11px] ${
              role.is_open
                ? 'border border-emerald-300/30 bg-emerald-300/10 text-emerald-200'
                : 'border border-red-300/30 bg-red-300/10 text-red-200'
            }`}
          >
            {role.is_open ? 'Role Open' : 'Role Filled'}
          </span>
          <span className="inline-flex items-center gap-1.5 rounded-full border border-blue-300/30 bg-blue-300/10 px-3 py-1 font-mono text-[11px] text-blue-200">
            <Database className="h-3.5 w-3.5" />
            {health?.vector_memory ?? 'memory'}
          </span>
          <button
            type="button"
            disabled={!role.is_open || closingRole}
            onClick={() => onCloseRole(role.id, true)}
            className="rounded-md border border-red-300/40 bg-red-300/10 px-3 py-2 text-xs font-semibold text-red-100 transition hover:bg-red-300/20 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {closingRole ? 'Closing...' : role.is_open ? 'Mark Role Filled' : 'Closed'}
          </button>
        </div>
      </div>

      <div className="mt-4 grid gap-3 md:grid-cols-3">
        <div className="rounded-md border border-white/10 bg-black/20 p-3">
          <p className="font-mono text-[10px] uppercase tracking-[0.18em] text-zinc-500">
            Experience
          </p>
          <p className="mt-2 text-sm text-zinc-300">{role.experience_required}</p>
        </div>
        <div className="rounded-md border border-white/10 bg-black/20 p-3 md:col-span-2">
          <p className="font-mono text-[10px] uppercase tracking-[0.18em] text-zinc-500">
            Tech stack / skills
          </p>
          <div className="mt-2 flex flex-wrap gap-1.5">
            {(role.tech_stack.length ? role.tech_stack : ['Not specified']).slice(0, 10).map((item) => (
              <span
                key={item}
                className="rounded border border-white/10 bg-white/5 px-2 py-0.5 text-xs text-zinc-300"
              >
                {item}
              </span>
            ))}
          </div>
        </div>
      </div>

      <div className="mt-5 grid gap-3 md:grid-cols-2">
        {role.criteria.map((criterion) => (
          <div key={criterion.id} className="rounded-md border border-white/10 bg-white/[0.03] p-3">
            <div className="flex items-center justify-between gap-3">
              <h3 className="text-sm font-semibold text-zinc-100">{criterion.label}</h3>
              <span className="font-mono text-xs text-grab-green">{criterion.weight}%</span>
            </div>
            <p className="mt-1 text-xs leading-5 text-zinc-400">{criterion.description}</p>
            <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-white/10">
              <div
                className="h-full rounded-full bg-grab-green"
                style={{ width: `${criterion.weight * 3.2}%` }}
              />
            </div>
          </div>
        ))}
      </div>

      <div className="mt-4 rounded-md border border-amber-300/20 bg-amber-300/10 p-3">
        <div className="flex items-start gap-2">
          <ShieldCheck className="mt-0.5 h-4 w-4 text-amber-200" />
          <p className="text-xs leading-5 text-amber-50/90">
            Recruiter recommendation only. The agent must ground every score in mock resume
            evidence, role criteria, or historical success patterns.
          </p>
        </div>
      </div>
    </section>
  );
}
