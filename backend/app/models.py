from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class Link(BaseModel):
    name: str
    url: str


class Criterion(BaseModel):
    id: str
    label: str
    description: str
    weight: int


class Role(BaseModel):
    id: str
    title: str
    level: str
    department: str
    location: str
    criteria: List[Criterion]
    grab_principles: List[str]
    experience_required: str = "Not specified"
    tech_stack: List[str] = Field(default_factory=list)
    responsibilities: List[str] = Field(default_factory=list)
    source_type: str = "seeded"
    job_description_text: str = ""
    is_open: bool = True


class Project(BaseModel):
    name: str
    description: str = ""
    tech_used: List[str] = Field(default_factory=list)
    url: str = ""


class Candidate(BaseModel):
    id: str
    name: str
    current_role: str
    years_experience: float
    skills: List[str]
    experience: List[str]
    projects: List[Project] = Field(default_factory=list)
    education: str
    source_type: str = "seeded"
    is_referral: bool = False
    tags: List[str] = Field(default_factory=list)
    links: List[Link] = Field(default_factory=list)
    resume_text: str = ""


class HistoricalProfile(BaseModel):
    id: str
    title: str
    patterns: List[str]
    outcomes: List[str]
    document: str


class ScoreDimension(BaseModel):
    name: str
    weight: int
    score: int
    evidence: List[str]
    risk: str


class ReasoningStep(BaseModel):
    step: int
    action: str
    tool: str
    input_summary: str
    output_summary: str
    evidence_refs: List[str] = Field(default_factory=list)


class AnalysisRun(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    id: str
    candidate_id: str
    role_id: str
    status: str
    final_score: int
    verdict: str
    dimensions: List[ScoreDimension]
    reasoning_log: List[ReasoningStep]
    similar_profiles: List[str]
    rationale: str
    formatted_resume: str = ""
    risks: List[str]
    next_steps: List[str]
    guardrails: List[str]
    shortlisted: bool = False
    shortlist_criteria_met: bool = False
    shortlist_criteria: List[str] = Field(default_factory=list)
    shortlist_percentile: float = 0.0
    shortlist_threshold_score: int = 0
    shortlist_target_percent: int = 15
    created_at: str
    model_mode: str


class WorkdayApplication(BaseModel):
    id: str
    role_id: str
    candidate_id: str
    analysis_run_id: Optional[str] = None
    source: str = "mock_workday"
    status: str
    submitted_at: str
    candidate_name: str
    candidate_email: str
    candidate_phone: str = ""
    error_message: str = ""


class AnalysisRequest(BaseModel):
    candidate_id: str
    role_id: str = "senior-software-engineer-payments"


class CandidateUploadResponse(BaseModel):
    candidate: Candidate


class RoleUploadResponse(BaseModel):
    role: Role


class RoleCloseResponse(BaseModel):
    role: Role
    purge_applicants: bool
    applications_removed: int = 0
    candidates_removed: int = 0
    analyses_removed: int = 0


class WorkdayApplicationResponse(BaseModel):
    application: WorkdayApplication
    candidate: Candidate
    role: Role
    analysis_run: Optional[AnalysisRun] = None


class CompareChatMessage(BaseModel):
    role: str
    content: str


class CompareChatRequest(BaseModel):
    role_id: str
    candidate_ids: List[str] = Field(default_factory=list)
    messages: List[CompareChatMessage] = Field(default_factory=list)


class CompareChatResponse(BaseModel):
    role_id: str
    compared_candidates: List[str] = Field(default_factory=list)
    answer: str


class ArchitectureResponse(BaseModel):
    title: str
    mermaid: str
    components: Dict[str, str]
