import {
  BookOpen,
  BriefcaseBusiness,
  Code2,
  GitBranch,
  GraduationCap,
  Layers3,
  Link as LinkIcon,
  Loader2,
  Star,
  Trophy,
  Users
} from 'lucide-react';
import { useEffect, useState } from 'react';
import { api } from '../lib/api';
import type { Candidate } from '../types/api';
import type { Project } from '../types/api';
import { VerificationPanel } from './VerificationPanel';

interface Props {
  candidate?: Candidate;
  roleId?: string;
}

type GithubStats = {
  username: string;
  name: string;
  public_repos: number;
  followers: number;
  following: number;
  bio: string;
  recent_pushes: number;
  recent_prs: number;
  profile_url: string;
  repo_count?: number;
  language_breakdown?: Record<string, number>;
  tech_stack?: string[];
} | null;

type LeetcodeStats = {
  username: string;
  total_solved: number;
  easy: number;
  medium: number;
  hard: number;
  ranking: number | null;
  profile_url: string;
} | null;

export function CandidateProfile({ candidate, roleId }: Props) {
  const [github, setGithub] = useState<GithubStats>(null);
  const [leetcode, setLeetcode] = useState<LeetcodeStats>(null);
  const [statsLoading, setStatsLoading] = useState(false);

  useEffect(() => {
    setGithub(null);
    setLeetcode(null);

    if (!candidate) return;

    setStatsLoading(true);
    api.externalStats(candidate.id)
      .then((response) => {
        setGithub(response.github);
        setLeetcode(response.leetcode);
      })
      .catch(() => {
        // optional enrichment only; keep profile visible even if external APIs fail
      })
      .finally(() => setStatsLoading(false));
  }, [candidate?.id]);

  if (!candidate) {
    return (
      <section className="panel p-4 text-sm text-zinc-400">
        Select a candidate to inspect their profile.
      </section>
    );
  }

  const initials = candidate.name
    .split(' ')
    .map((part) => part[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();

  const projects: Project[] = candidate.projects ?? [];
  const githubTopLanguages = github?.language_breakdown
    ? Object.entries(github.language_breakdown)
        .sort((a, b) => b[1] - a[1])
        .slice(0, 8)
    : [];
  const githubTopStack = (github?.tech_stack ?? []).slice(0, 12);

  return (
    <section className="panel p-4">
      <p className="font-mono text-[11px] uppercase tracking-[0.22em] text-zinc-500">
        Candidate profile
      </p>
      <div className="mt-3 flex flex-wrap items-start gap-4">
        <div className="flex h-14 w-14 items-center justify-center rounded-full border border-grab-green/30 bg-grab-green/10 text-lg font-bold text-grab-green">
          {initials}
        </div>
        <div className="min-w-0 flex-1">
          <h2 className="text-xl font-semibold text-zinc-50">{candidate.name}</h2>
          <p className="mt-1 text-sm text-zinc-400">{candidate.current_role}</p>
          <div className="mt-3 flex flex-wrap gap-2">
            <span className="inline-flex items-center gap-1.5 rounded border border-white/10 bg-white/5 px-2.5 py-1 font-mono text-[11px] text-zinc-300">
              <BriefcaseBusiness className="h-3.5 w-3.5 text-blue-200" />
              {candidate.years_experience || 'Unknown'} yrs
            </span>
            <span className="inline-flex items-center gap-1.5 rounded border border-white/10 bg-white/5 px-2.5 py-1 font-mono text-[11px] text-zinc-300">
              <Layers3 className="h-3.5 w-3.5 text-grab-green" />
              {candidate.source_type}
            </span>
          </div>
        </div>
      </div>

      {/* Verification Panel */}
      <VerificationPanel candidateId={candidate.id} roleId={roleId} />

      <div className="mt-5 grid gap-4 lg:grid-cols-2">
        <div>
          <h3 className="flex items-center gap-2 font-mono text-[11px] uppercase tracking-[0.2em] text-zinc-500">
            <BriefcaseBusiness className="h-3.5 w-3.5" />
            Key experience
          </h3>
          <ul className="mt-3 space-y-2">
            {candidate.experience.map((item, index) => (
              <li key={`${item}-${index}`} className="break-words rounded border border-white/10 bg-white/[0.03] p-3 text-sm leading-6 text-zinc-300">
                {item}
              </li>
            ))}
          </ul>

          <h3 className="mt-5 flex items-center gap-2 font-mono text-[11px] uppercase tracking-[0.2em] text-zinc-500">
            <Code2 className="h-3.5 w-3.5" />
            Projects
          </h3>
          {projects.length > 0 ? (
            <ul className="mt-3 space-y-3">
              {projects.map((project, index) => (
                <li
                  key={`project-${project.name}-${index}`}
                  className="rounded border border-blue-300/20 bg-blue-300/[0.06] p-3"
                >
                  <div className="flex items-start justify-between gap-2">
                    <p className="text-sm font-semibold text-zinc-100">{project.name}</p>
                    {project.url && (
                      <a
                        href={project.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="shrink-0 rounded border border-white/10 px-2 py-0.5 text-[10px] text-zinc-400 transition hover:border-white/20 hover:text-zinc-200"
                      >
                        View
                      </a>
                    )}
                  </div>
                  {project.description && (
                    <p className="mt-1 text-xs leading-5 text-zinc-300">{project.description}</p>
                  )}
                  {project.tech_used.length > 0 && (
                    <div className="mt-2 flex flex-wrap gap-1">
                      {project.tech_used.map((tech) => (
                        <span key={tech} className="rounded-full border border-white/10 bg-white/5 px-2 py-0.5 text-[10px] text-zinc-400">
                          {tech}
                        </span>
                      ))}
                    </div>
                  )}
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-3 rounded border border-white/10 bg-white/[0.03] p-3 text-sm text-zinc-400">
              No projects extracted from this resume. Upload a resume with a Projects section to populate this.
            </p>
          )}
        </div>
        <div>
          <h3 className="flex items-center gap-2 font-mono text-[11px] uppercase tracking-[0.2em] text-zinc-500">
            <Layers3 className="h-3.5 w-3.5" />
            Skills
          </h3>
          <div className="mt-3 flex flex-wrap gap-2">
            {candidate.skills.map((skill) => (
              <span key={skill} className="rounded border border-white/10 bg-white/5 px-2.5 py-1 text-xs text-zinc-300">
                {skill}
              </span>
            ))}
          </div>
          <h3 className="mt-5 flex items-center gap-2 font-mono text-[11px] uppercase tracking-[0.2em] text-zinc-500">
            <GraduationCap className="h-3.5 w-3.5" />
            Education
          </h3>
          <p className="break-words mt-3 rounded border border-white/10 bg-white/[0.03] p-3 text-sm text-zinc-300">
            {candidate.education}
          </p>
          {candidate.links && candidate.links.length > 0 && (
            <>
              <h3 className="mt-5 flex items-center gap-2 font-mono text-[11px] uppercase tracking-[0.2em] text-zinc-500">
                <LinkIcon className="h-3.5 w-3.5" />
                Links
              </h3>
              <div className="mt-3 space-y-2">
                {candidate.links.map((link) => (
                  <a
                    key={link.url}
                    href={link.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="break-words flex items-center gap-2 rounded border border-grab-green/30 bg-grab-green/5 px-3 py-2 text-xs transition hover:border-grab-green/60 hover:bg-grab-green/10"
                  >
                    <LinkIcon className="h-3.5 w-3.5 shrink-0 text-grab-green" />
                    <span className="text-zinc-300">{link.name}</span>
                  </a>
                ))}
              </div>
            </>
          )}

          {statsLoading && (
            <div className="mt-5 flex items-center gap-2 text-xs text-zinc-500">
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
              Fetching GitHub and LeetCode stats...
            </div>
          )}

          {github && (
            <>
              <h3 className="mt-5 flex items-center gap-2 font-mono text-[11px] uppercase tracking-[0.2em] text-zinc-500">
                <GitBranch className="h-3.5 w-3.5" />
                GitHub activity
              </h3>
              <a
                href={github.profile_url}
                target="_blank"
                rel="noopener noreferrer"
                className="mt-3 block rounded border border-white/10 bg-white/[0.03] p-3 transition hover:border-white/20 hover:bg-white/5"
              >
                <p className="text-xs font-semibold text-zinc-200">@{github.username}</p>
                {github.bio && <p className="mt-1 text-[11px] text-zinc-500">{github.bio}</p>}
                <div className="mt-3 flex flex-wrap gap-3">
                  <span className="flex items-center gap-1 text-xs text-zinc-400">
                    <BookOpen className="h-3.5 w-3.5 text-blue-300" />
                    {github.repo_count ?? github.public_repos} repos
                  </span>
                  <span className="flex items-center gap-1 text-xs text-zinc-400">
                    <Users className="h-3.5 w-3.5 text-purple-300" />
                    {github.followers} followers
                  </span>
                  <span className="flex items-center gap-1 text-xs text-zinc-400">
                    <GitBranch className="h-3.5 w-3.5 text-grab-green" />
                    {github.recent_pushes} recent pushes
                  </span>
                  <span className="flex items-center gap-1 text-xs text-zinc-400">
                    <Code2 className="h-3.5 w-3.5 text-amber-300" />
                    {github.recent_prs} recent PRs
                  </span>
                </div>

                {githubTopLanguages.length > 0 && (
                  <div className="mt-3">
                    <p className="text-[11px] text-zinc-500">Top languages (all repos)</p>
                    <div className="mt-1 flex flex-wrap gap-1.5">
                      {githubTopLanguages.map(([lang, bytes]) => (
                        <span
                          key={lang}
                          className="rounded-full border border-white/10 bg-white/5 px-2 py-0.5 text-[10px] text-zinc-300"
                        >
                          {lang} 
                        </span>
                      ))}
                    </div>
                  </div>
                )}

                {githubTopStack.length > 0 && (
                  <div className="mt-3">
                    <p className="text-[11px] text-zinc-500">Detected tech stack</p>
                    <div className="mt-1 flex flex-wrap gap-1.5">
                      {githubTopStack.map((tech) => (
                        <span
                          key={tech}
                          className="rounded-full border border-grab-green/30 bg-grab-green/5 px-2 py-0.5 text-[10px] text-grab-green"
                        >
                          {tech}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </a>
            </>
          )}

          {leetcode && (
            <>
              <h3 className="mt-5 flex items-center gap-2 font-mono text-[11px] uppercase tracking-[0.2em] text-zinc-500">
                <Trophy className="h-3.5 w-3.5" />
                LeetCode stats
              </h3>
              <a
                href={leetcode.profile_url}
                target="_blank"
                rel="noopener noreferrer"
                className="mt-3 block rounded border border-white/10 bg-white/[0.03] p-3 transition hover:border-white/20 hover:bg-white/5"
              >
                <div className="flex items-center justify-between gap-2">
                  <p className="text-xs font-semibold text-zinc-200">@{leetcode.username}</p>
                  {leetcode.ranking && (
                    <span className="flex items-center gap-1 font-mono text-[10px] text-amber-300">
                      <Star className="h-3 w-3" />
                      Rank #{leetcode.ranking.toLocaleString()}
                    </span>
                  )}
                </div>
                <div className="mt-3 flex flex-wrap gap-2">
                  <span className="rounded-full border border-white/10 bg-white/5 px-2.5 py-1 font-mono text-[11px] text-zinc-200">
                    Total: <span className="font-bold text-grab-green">{leetcode.total_solved}</span>
                  </span>
                  <span className="rounded-full border border-emerald-300/30 bg-emerald-300/10 px-2.5 py-1 font-mono text-[11px] text-emerald-200">
                    Easy: {leetcode.easy}
                  </span>
                  <span className="rounded-full border border-amber-300/30 bg-amber-300/10 px-2.5 py-1 font-mono text-[11px] text-amber-200">
                    Medium: {leetcode.medium}
                  </span>
                  <span className="rounded-full border border-red-300/30 bg-red-300/10 px-2.5 py-1 font-mono text-[11px] text-red-200">
                    Hard: {leetcode.hard}
                  </span>
                </div>
              </a>
            </>
          )}
        </div>
      </div>
    </section>
  );
}

