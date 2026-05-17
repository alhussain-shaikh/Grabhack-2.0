export interface Criterion {
  id: string;
  label: string;
  description: string;
  weight: number;
}

export interface Role {
  id: string;
  title: string;
  level: string;
  department: string;
  location: string;
  criteria: Criterion[];
  grab_principles: string[];
  experience_required: string;
  tech_stack: string[];
  responsibilities: string[];
  source_type: string;
  job_description_text: string;
  is_open: boolean;
}

export interface RoleCloseResponse {
  role: Role;
  purge_applicants: boolean;
  applications_removed: number;
  candidates_removed: number;
  analyses_removed: number;
}

export interface Link {
  name: string;
  url: string;
}

export interface Project {
  name: string;
  description: string;
  tech_used: string[];
  url: string;
}

export interface Candidate {
  id: string;
  name: string;
  current_role: string;
  years_experience: number;
  skills: string[];
  experience: string[];
  projects: Project[];
  education: string;
  source_type: string;
  is_referral: boolean;
  tags: string[];
  links: Link[];
  resume_text: string;
}

export interface ScoreDimension {
  name: string;
  weight: number;
  score: number;
  evidence: string[];
  risk: string;
}

export interface ReasoningStep {
  step: number;
  action: string;
  tool: string;
  input_summary: string;
  output_summary: string;
  evidence_refs: string[];
}

export interface AnalysisRun {
  id: string;
  candidate_id: string;
  role_id: string;
  status: string;
  final_score: number;
  verdict: string;
  dimensions: ScoreDimension[];
  reasoning_log: ReasoningStep[];
  similar_profiles: string[];
  rationale: string;
  formatted_resume: string;
  risks: string[];
  next_steps: string[];
  guardrails: string[];
  shortlisted: boolean;
  shortlist_criteria_met: boolean;
  shortlist_criteria: string[];
  shortlist_percentile: number;
  shortlist_threshold_score: number;
  shortlist_target_percent: number;
  created_at: string;
  model_mode: string;
}

export interface WorkdayApplication {
  id: string;
  role_id: string;
  candidate_id: string;
  analysis_run_id?: string | null;
  source: string;
  status: string;
  submitted_at: string;
  candidate_name: string;
  candidate_email: string;
  candidate_phone: string;
  error_message: string;
}

export interface WorkdayApplicationResponse {
  application: WorkdayApplication;
  candidate: Candidate;
  role: Role;
  analysis_run?: AnalysisRun | null;
}

export interface ArchitectureResponse {
  title: string;
  mermaid: string;
  components: Record<string, string>;
}

export interface HealthResponse {
  status: string;
  database: string;
  vector_memory: string;
  llm_provider: string;
  llm_model: string;
  llm_configured: boolean;
  bedrock_region?: string | null;
  openai_configured: boolean;
  mock_data: boolean;
}

export interface CompareChatMessage {
  role: 'user' | 'assistant';
  content: string;
}

export interface CompareChatResponse {
  role_id: string;
  compared_candidates: string[];
  answer: string;
}
