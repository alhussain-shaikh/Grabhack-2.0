import type {
  AnalysisRun,
  ArchitectureResponse,
  Candidate,
  CompareChatMessage,
  CompareChatResponse,
  HealthResponse,
  Role,
  RoleCloseResponse,
  WorkdayApplication,
  WorkdayApplicationResponse
} from '../types/api';

const API_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000';
const REQUEST_TIMEOUT_MS = 15000;
const UPLOAD_TIMEOUT_MS = 120000; // 2 minutes for resume parsing + analysis
const WORKDAY_SUBMIT_TIMEOUT_MS = 180000; // 3 minutes for submit + auto-analysis
const RUN_ANALYSIS_TIMEOUT_MS = 180000; // 3 minutes for manual agent analysis
const EXTERNAL_STATS_TIMEOUT_MS = 90000; // 90 seconds for GitHub/LeetCode enrichment
const VERIFY_CLAIMS_TIMEOUT_MS = 120000; // 2 minutes for full verification pipeline
const COMPARE_CHAT_TIMEOUT_MS = 120000; // 2 minutes for compare conversation
const SAFE_RETRY_ATTEMPTS = 2;

function shouldRetry(error: unknown): boolean {
  if (!(error instanceof Error)) return false;
  const lower = error.message.toLowerCase();
  return lower.includes('network') || lower.includes('timeout') || lower.includes('failed to fetch');
}

async function withTimeoutFetch(input: string, init?: RequestInit, customTimeoutMs?: number): Promise<Response> {
  const controller = new AbortController();
  const timeoutMs = customTimeoutMs ?? REQUEST_TIMEOUT_MS;
  const timeout = window.setTimeout(() => controller.abort(), timeoutMs);
  try {
    return await fetch(input, { ...init, signal: controller.signal });
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') {
      throw new Error('Request timed out. Please try again.');
    }
    throw error;
  } finally {
    window.clearTimeout(timeout);
  }
}

async function requestWithRetries<T>(path: string, init?: RequestInit, timeoutMs?: number): Promise<T> {
  const method = init?.method?.toUpperCase() ?? 'GET';
  const retries = method === 'GET' ? SAFE_RETRY_ATTEMPTS : 0;

  let attempt = 0;
  while (true) {
    try {
      const response = await withTimeoutFetch(`${API_URL}${path}`, init, timeoutMs);
      if (!response.ok) {
        const body = await response.json().catch(() => ({ detail: response.statusText }));
        throw new Error(body.detail ?? 'API request failed');
      }
      return (await response.json()) as T;
    } catch (error) {
      if (attempt >= retries || !shouldRetry(error)) {
        throw error instanceof Error ? error : new Error('API request failed');
      }
      attempt += 1;
    }
  }
}

async function request<T>(path: string, init?: RequestInit, timeoutMs?: number): Promise<T> {
  return requestWithRetries<T>(path, init, timeoutMs);
}

export const api = {
  health: () => request<HealthResponse>('/api/health'),
  roles: () => request<Role[]>('/api/roles'),
  candidates: () => request<Candidate[]>('/api/candidates'),
  runAnalysis: (candidateId: string, roleId: string) =>
    request<AnalysisRun>('/api/analysis/run', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ candidate_id: candidateId, role_id: roleId })
    }, RUN_ANALYSIS_TIMEOUT_MS),
  uploadCandidate: async (file: File, isReferral = false) => {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('is_referral', isReferral ? 'true' : 'false');
    const response = await request<{ candidate: Candidate }>('/api/candidates/upload', {
      method: 'POST',
      body: formData
    }, UPLOAD_TIMEOUT_MS);
    return response.candidate;
  },
  uploadRole: async (file: File) => {
    const formData = new FormData();
    formData.append('file', file);
    const response = await request<{ role: Role }>('/api/roles/upload', {
      method: 'POST',
      body: formData
    });
    return response.role;
  },
  closeRole: (roleId: string, purgeApplicants = true) =>
    request<RoleCloseResponse>(
      `/api/roles/${encodeURIComponent(roleId)}/close?purge_applicants=${purgeApplicants ? 'true' : 'false'}`,
      {
        method: 'POST'
      }
    ),
  submitWorkdayApplication: async (
    roleId: string,
    candidateName: string,
    candidateEmail: string,
    candidatePhone: string,
    file: File,
    isReferral = false
  ) => {
    const formData = new FormData();
    formData.append('role_id', roleId);
    formData.append('candidate_name', candidateName);
    formData.append('candidate_email', candidateEmail);
    formData.append('candidate_phone', candidatePhone);
    formData.append('is_referral', isReferral ? 'true' : 'false');
    formData.append('file', file);
    return request<WorkdayApplicationResponse>('/api/workday/applications', {
      method: 'POST',
      body: formData
    }, WORKDAY_SUBMIT_TIMEOUT_MS);
  },
  workdayApplications: () => request<WorkdayApplication[]>('/api/workday/applications'),
  deleteCandidate: (candidateId: string) =>
    request<{ id: string; deleted: boolean }>(`/api/candidates/${encodeURIComponent(candidateId)}`, {
      method: 'DELETE'
    }),
  externalStats: (candidateId: string) =>
    request<{
      github: {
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
      leetcode: {
        username: string;
        total_solved: number;
        easy: number;
        medium: number;
        hard: number;
        ranking: number | null;
        profile_url: string;
      } | null;
    }>(`/api/candidates/${encodeURIComponent(candidateId)}/external-stats`, undefined, EXTERNAL_STATS_TIMEOUT_MS),
  verifyClaims: (candidateId: string, roleId?: string) => {
    const params = roleId ? `?role_id=${encodeURIComponent(roleId)}` : '';
    return request<{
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
    }>(`/api/candidates/${encodeURIComponent(candidateId)}/verify-claims${params}`, undefined, VERIFY_CLAIMS_TIMEOUT_MS);
  },
  compareChat: (roleId: string, candidateIds: string[], messages: CompareChatMessage[]) =>
    request<CompareChatResponse>(
      '/api/compare/chat',
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          role_id: roleId,
          candidate_ids: candidateIds,
          messages
        })
      },
      COMPARE_CHAT_TIMEOUT_MS
    ),
  get: <T>(path: string) => request<T>(path),
  architecture: () => request<ArchitectureResponse>('/api/architecture')
};
