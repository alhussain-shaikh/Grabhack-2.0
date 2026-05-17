import { BookOpen, CheckCircle2, Lock, PlayCircle, Rocket } from 'lucide-react';
import type { ReactNode } from 'react';

export function DocsView() {
  return (
    <div className="grid gap-4 xl:grid-cols-[1fr_360px]">
      <section className="panel p-5">
        <p className="font-mono text-[11px] uppercase tracking-[0.22em] text-zinc-500">
          README summary
        </p>
        <h2 className="mt-2 text-2xl font-semibold text-zinc-50">
          A-Player Identification Agent
        </h2>
        <p className="mt-3 max-w-3xl text-sm leading-6 text-zinc-300">
          This prototype reduces recruiter cognitive load by converting high-volume resume
          review into an explainable agent workflow. It does not replace recruiter judgment;
          it highlights the best-fit candidates, evidence, risks, and follow-up probes.
        </p>

        <div className="mt-6 grid gap-3 md:grid-cols-2">
          <DocBlock
            icon={<Rocket className="h-4 w-4 text-grab-green" />}
            title="Problem"
            text="Manual vetting is slow, inconsistent, and mentally expensive when each candidate requires nuanced reasoning across role fit, growth, impact, and culture."
          />
          <DocBlock
            icon={<PlayCircle className="h-4 w-4 text-blue-200" />}
            title="Demo flow"
            text="Pick a seeded role or upload a JD, submit a candidate through Mock Workday, then inspect the auto-generated reasoning log and recruiter next steps."
          />
          <DocBlock
            icon={<BookOpen className="h-4 w-4 text-amber-200" />}
            title="Toolkit"
            text="React, Vite, Tailwind, FastAPI, Pydantic, SQLite, Chroma, OpenAI, and deterministic fallback scoring."
          />
          <DocBlock
            icon={<Lock className="h-4 w-4 text-red-200" />}
            title="Guardrails"
            text="No browser API keys, mock data only, structured LLM output, evidence-grounded claims, and recruiter recommendation framing."
          />
        </div>
      </section>

      <section className="panel p-5">
        <p className="font-mono text-[11px] uppercase tracking-[0.22em] text-zinc-500">
          Acceptance checklist
        </p>
        <ul className="mt-4 space-y-3 text-sm leading-6 text-zinc-300">
          {[
            'Functional backend routes exist for the multi-role catalog, JD upload, mock Workday intake, candidate upload, analysis, and architecture.',
            'Every analysis run persists to SQLite for auditability.',
            'Vector memory retrieves mock historical success patterns.',
            'Reasoning log is exportable as JSON.',
            'OpenAI can be enabled with an environment variable, with local fallback when absent.'
          ].map((item) => (
            <li key={item} className="flex gap-2">
              <CheckCircle2 className="mt-1 h-4 w-4 shrink-0 text-grab-green" />
              <span>{item}</span>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}

function DocBlock({ icon, title, text }: { icon: ReactNode; title: string; text: string }) {
  return (
    <div className="rounded-md border border-white/10 bg-white/[0.03] p-4">
      <div className="flex items-center gap-2 text-sm font-semibold text-zinc-100">
        {icon}
        {title}
      </div>
      <p className="mt-2 text-sm leading-6 text-zinc-400">{text}</p>
    </div>
  );
}
