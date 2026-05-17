import { AlertCircle, CheckCircle2, Eye, XCircle } from 'lucide-react';
import { useEffect, useState } from 'react';
import { api } from '../lib/api';

const verificationCache = new Map<string, VerificationResponse>();

function verificationCacheKey(candidateId: string, roleId?: string): string {
  return `verification:${candidateId}:${roleId ?? 'none'}`;
}

function readVerificationCache(key: string): VerificationResponse | null {
  const memoryHit = verificationCache.get(key);
  if (memoryHit) return memoryHit;

  try {
    const raw = sessionStorage.getItem(key);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as VerificationResponse;
    verificationCache.set(key, parsed);
    return parsed;
  } catch {
    return null;
  }
}

function writeVerificationCache(key: string, value: VerificationResponse): void {
  verificationCache.set(key, value);
  try {
    sessionStorage.setItem(key, JSON.stringify(value));
  } catch {
    // Ignore sessionStorage quota/access errors and keep memory cache only.
  }
}

interface VerificationResponse {
  candidate_id: string;
  candidate_name: string;
  years_experience: number;
  role_context: string | null;
  verification: {
    confidence: 'high' | 'medium' | 'low';
    flag_count: number;
    flags: string[];
    note: string;
  };
  skill_verification?: {
    claimed_skills: string[];
    verified_skills: string[];
    unverified_skills: string[];
    github_skills: string[];
    leetcode_languages: string[];
    verification_score: number;
  };
  external: {
    github: any | null;
    leetcode: any | null;
    linkedin: any | null;
    profile_match: {
      score: number;
      level: string;
      username_similarity: number;
      github_name_match: boolean;
      linkedin_name_match: boolean;
      checks: string[];
    };
  };
}

interface Props {
  candidateId?: string;
  roleId?: string;
}

export function VerificationPanel({ candidateId, roleId }: Props) {
  const [data, setData] = useState<VerificationResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!candidateId) return;

    const cacheKey = verificationCacheKey(candidateId, roleId);
    const cached = readVerificationCache(cacheKey);
    if (cached) {
      setError(null);
      setData(cached);
      setLoading(false);
      return;
    }

    setLoading(true);
    setError(null);
    setData(null);

    api
      .verifyClaims(candidateId, roleId)
      .then((response) => {
        writeVerificationCache(cacheKey, response);
        setData(response);
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [candidateId, roleId]);

  if (!candidateId) return null;

  if (loading) {
    return (
      <div className="rounded border border-white/10 bg-white/[0.02] p-4">
        <p className="flex items-center gap-2 text-xs text-zinc-500">
          <div className="h-3 w-3 animate-pulse rounded-full bg-grab-green" />
          Verifying profile claims...
        </p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded border border-red-500/30 bg-red-500/5 p-4">
        <p className="flex items-start gap-2 text-xs text-red-400">
          <AlertCircle className="h-3.5 w-3.5 shrink-0 mt-0.5" />
          <span>Verification unavailable: {error}</span>
        </p>
      </div>
    );
  }

  if (!data) return null;

  const { verification, external } = data;
  const { confidence, flag_count, flags } = verification;
  const { profile_match } = external;

  const confidenceColor =
    confidence === 'high'
      ? 'bg-green-500/10 border-green-500/30 text-green-400'
      : confidence === 'medium'
        ? 'bg-yellow-500/10 border-yellow-500/30 text-yellow-400'
        : 'bg-red-500/10 border-red-500/30 text-red-400';

  const confidenceIcon =
    confidence === 'high' ? (
      <CheckCircle2 className="h-4 w-4" />
    ) : confidence === 'medium' ? (
      <AlertCircle className="h-4 w-4" />
    ) : (
      <XCircle className="h-4 w-4" />
    );

  return (
    <div className="mt-5 rounded border border-white/10 bg-white/[0.02] p-4">
      <div className="flex items-center justify-between gap-2 mb-4">
        <div className="flex items-center gap-2 font-mono text-[11px] uppercase tracking-[0.2em] text-zinc-500">
          <Eye className="h-3.5 w-3.5" />
          Profile Verification
        </div>
        {data.role_context && (
          <span className="inline-flex items-center gap-1 rounded bg-grab-green/10 border border-grab-green/30 px-2 py-1 text-[10px] font-mono text-grab-green">
            Role: {data.role_context}
          </span>
        )}
      </div>

      {/* Trust Score */}
      <div className={`rounded border p-3 mb-4 flex items-center justify-between ${confidenceColor}`}>
        <div className="flex items-center gap-2">
          {confidenceIcon}
          <span className="text-sm font-semibold capitalize">{confidence} Confidence</span>
        </div>
        <span className="text-xs font-mono bg-white/10 px-2 py-1 rounded">
          {profile_match.score}/100
        </span>
      </div>

      {/* Profile Match Details */}
      <div className="mb-4 rounded border border-white/10 bg-white/[0.03] p-3">
        <p className="text-xs font-semibold text-zinc-200 mb-2">Profile Alignment</p>
        <div className="space-y-2 text-[11px]">
          <div className="flex items-center justify-between">
            <span className="text-zinc-400">Username Match:</span>
            <span className="text-zinc-300 font-mono">
              {(profile_match.username_similarity * 100).toFixed(0)}%
            </span>
          </div>
          {profile_match.github_name_match && (
            <div className="flex items-center gap-1 text-green-400">
              <CheckCircle2 className="h-3 w-3" />
              <span>GitHub name matches resume</span>
            </div>
          )}
          {profile_match.linkedin_name_match && (
            <div className="flex items-center gap-1 text-green-400">
              <CheckCircle2 className="h-3 w-3" />
              <span>LinkedIn name matches resume</span>
            </div>
          )}
        </div>
      </div>

      {/* Platform Verification */}
      <div className="mb-4 rounded border border-white/10 bg-white/[0.03] p-3">
        <p className="text-xs font-semibold text-zinc-200 mb-2">Verified Platforms</p>
        <div className="flex gap-2">
          {external.github && (
            <div className="flex items-center gap-1 rounded bg-green-500/10 border border-green-500/30 px-2 py-1">
              <CheckCircle2 className="h-3 w-3 text-green-400" />
              <span className="text-[10px] text-green-400">GitHub</span>
            </div>
          )}
          {external.leetcode && (
            <div className="flex items-center gap-1 rounded bg-green-500/10 border border-green-500/30 px-2 py-1">
              <CheckCircle2 className="h-3 w-3 text-green-400" />
              <span className="text-[10px] text-green-400">LeetCode</span>
            </div>
          )}
          {external.linkedin && (
            <div className="flex items-center gap-1 rounded bg-green-500/10 border border-green-500/30 px-2 py-1">
              <CheckCircle2 className="h-3 w-3 text-green-400" />
              <span className="text-[10px] text-green-400">LinkedIn</span>
            </div>
          )}
        </div>
      </div>

      {/* Red Flags */}
      {flag_count > 0 && (
        <div className="rounded border border-red-500/30 bg-red-500/5 p-3">
          <p className="text-xs font-semibold text-red-400 mb-2 flex items-center gap-1">
            <AlertCircle className="h-3.5 w-3.5" />
            {flag_count} Verification Issue{flag_count !== 1 ? 's' : ''}
          </p>
          <ul className="space-y-1 text-[10px] text-red-300">
            {flags.map((flag, i) => (
              <li key={i} className="flex gap-2">
                <span className="shrink-0 mt-0.5">•</span>
                <span>{flag}</span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {flag_count === 0 && (
        <div className="rounded border border-green-500/30 bg-green-500/5 p-3">
          <p className="text-xs font-semibold text-green-400 flex items-center gap-1">
            <CheckCircle2 className="h-3.5 w-3.5" />
            No verification issues detected
          </p>
        </div>
      )}

      {/* Skill Verification */}
      {data.skill_verification && data.skill_verification.claimed_skills.length > 0 && (
        <div className="mb-4 rounded border border-white/10 bg-white/[0.03] p-3">
          <div className="flex items-center justify-between mb-2">
            <p className="text-xs font-semibold text-zinc-200">Skills Verification</p>
            <span className="text-xs font-mono text-zinc-400">
              {Math.round(data.skill_verification.verification_score)}% verified
            </span>
          </div>
          
          {/* Verified Skills */}
          {data.skill_verification.verified_skills.length > 0 && (
            <div className="mb-2">
              <p className="text-[11px] text-green-400 mb-1">✓ Verified on GitHub/LeetCode:</p>
              <div className="flex flex-wrap gap-1">
                {data.skill_verification.verified_skills.map((skill) => (
                  <span key={skill} className="inline-flex items-center gap-1 rounded bg-green-500/10 border border-green-500/20 px-2 py-0.5 text-[10px] text-green-300">
                    {skill}
                  </span>
                ))}
              </div>
            </div>
          )}
          
          {/* Unverified Skills */}
          {data.skill_verification.unverified_skills.length > 0 && (
            <div>
              <p className="text-[11px] text-yellow-400 mb-1">⚠ Claimed but not found:</p>
              <div className="flex flex-wrap gap-1">
                {data.skill_verification.unverified_skills.map((skill) => (
                  <span key={skill} className="inline-flex items-center gap-1 rounded bg-yellow-500/10 border border-yellow-500/20 px-2 py-0.5 text-[10px] text-yellow-300">
                    {skill}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Note */}
      <p className="mt-3 text-[10px] text-zinc-500 italic">{verification.note}</p>
    </div>
  );
}
