import asyncio
import uuid
from collections import defaultdict
from datetime import datetime
from difflib import SequenceMatcher
import math
import os
import re
from typing import Any, Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from .agent import APlayerAgent
from .config import AWS_REGION, BEDROCK_MODEL_ID, CHROMA_PATH, DB_PATH, LLM_PROVIDER, OPENAI_MODEL, SEED_MOCK_DATA
from .jd_parser import parse_job_description_text
from .llm import get_compare_chat_reply, parse_resume_with_agent
from .models import (
    AnalysisRequest,
    AnalysisRun,
    ArchitectureResponse,
    Candidate,
    CandidateUploadResponse,
    CompareChatRequest,
    CompareChatResponse,
    Role,
    RoleCloseResponse,
    RoleUploadResponse,
    WorkdayApplication,
    WorkdayApplicationResponse,
)
from .resume_parser import extract_upload_text
from .storage import Store
from .vector_store import VectorMemory


# Role-based verification requirements
# Maps role keywords to platform importance levels
ROLE_VERIFICATION_REQUIREMENTS = {
    "backend": {
        "github": "critical",
        "leetcode": "important",
        "linkedin": "nice",
        "requires_coding_platform": True,
        "description": "Backend engineering requires GitHub activity and LeetCode prowess"
    },
    "frontend": {
        "github": "critical",
        "portfolio": "important",
        "linkedin": "nice",
        "requires_coding_platform": True,
        "description": "Frontend engineering requires GitHub portfolio and live demos"
    },
    "fullstack": {
        "github": "critical",
        "leetcode": "nice",
        "linkedin": "nice",
        "requires_coding_platform": True,
        "description": "Full-stack requires strong GitHub presence"
    },
    "product manager": {
        "linkedin": "critical",
        "medium": "important",
        "blog": "important",
        "github": "not_required",
        "requires_coding_platform": False,
        "description": "Product managers need LinkedIn activity, blog/Medium posts"
    },
    "pm": {
        "linkedin": "critical",
        "medium": "important",
        "blog": "important",
        "github": "not_required",
        "requires_coding_platform": False,
        "description": "Product managers need LinkedIn activity, blog/Medium posts"
    },
    "data scientist": {
        "github": "important",
        "kaggle": "important",
        "linkedin": "nice",
        "requires_coding_platform": True,
        "description": "Data scientists need GitHub repos and Kaggle contributions"
    },
    "data engineer": {
        "github": "critical",
        "linkedin": "nice",
        "leetcode": "nice",
        "requires_coding_platform": True,
        "description": "Data engineers need strong GitHub portfolios"
    },
    "devops": {
        "github": "critical",
        "linkedin": "nice",
        "requires_coding_platform": True,
        "description": "DevOps requires GitHub projects and infrastructure code samples"
    },
}

def _infer_role_requirements(role_name: Optional[str] = None) -> dict[str, str]:
    """
    Infer verification requirements based on role name.
    Returns a dict with platform priorities: 'critical', 'important', 'nice', 'not_required'
    """
    if not role_name:
        # Default: all platforms important (safest approach)
        return {
            "github": "important",
            "leetcode": "important",
            "linkedin": "important",
            "portfolio": "nice",
            "medium": "nice",
            "kaggle": "nice",
            "requires_coding_platform": True,
        }
    
    role_lower = role_name.lower().strip()
    for keyword, requirements in ROLE_VERIFICATION_REQUIREMENTS.items():
        if keyword in role_lower:
            return requirements
    
    # Fallback to defaults if no match
    return {
        "github": "important",
        "leetcode": "important",
        "linkedin": "important",
        "portfolio": "nice",
        "requires_coding_platform": True,
    }


store = Store(DB_PATH, include_seed_data=SEED_MOCK_DATA)
memory = VectorMemory(CHROMA_PATH)
agent = APlayerAgent(memory)

app = FastAPI(
    title="A-Player Identification Agent",
    description="Mock Grab hackathon prototype for explainable agentic candidate vetting.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
SHORTLIST_TARGET_PERCENT = 15
SHORTLIST_MIN_SCORE = 80


def _find_dimension_evidence(run: AnalysisRun, prefix: str) -> str:
    lower_prefix = prefix.lower()
    for dimension in run.dimensions:
        for item in dimension.evidence:
            if item.lower().startswith(lower_prefix):
                return item[len(prefix):].strip()
    return ""


def _dim_score(run: AnalysisRun, name: str) -> int:
    """Return dimension score by name (case-insensitive), 0 if not found."""
    for dim in run.dimensions:
        if dim.name.lower() == name.lower():
            return dim.score
    return 0


def _run_sort_key(run: AnalysisRun) -> tuple:
    """Primary: final_score. Tiebreakers: trajectory (experience), impact (projects), technical (understanding)."""
    return (
        run.final_score,
        _dim_score(run, "Trajectory"),
        _dim_score(run, "Impact"),
        _dim_score(run, "Technical"),
    )


# Percentile cap applied when verification confidence is low.
_LOW_VERIFICATION_PERCENTILE_CAP = 30.0


def _annotate_shortlist(
    run: AnalysisRun,
    verification_confidence: Optional[str] = None,
) -> AnalysisRun:
    """Compute shortlist status, percentile, and criteria for an analysis run.

    If *verification_confidence* is ``"low"`` the candidate is automatically
    blocked from being shortlisted and their percentile is capped at
    ``_LOW_VERIFICATION_PERCENTILE_CAP`` to ensure the agent verdict, shortlist
    flag, and percentile are all consistent with the profile verification result.
    """
    verification_gate_failed = str(verification_confidence or "").lower() == "low"

    role_runs = store.list_analysis_by_role(run.role_id)
    if not role_runs:
        high_score_gate_met = run.final_score >= SHORTLIST_MIN_SCORE
        criteria_met = high_score_gate_met and not verification_gate_failed
        run.shortlisted = criteria_met
        run.shortlist_criteria_met = criteria_met
        run.shortlist_criteria = [
            f"high_score_gate: {'pass' if high_score_gate_met else 'fail'} ({run.final_score}/{SHORTLIST_MIN_SCORE})",
            "score_cutoff: pass",
            "tech_stack_match: pass",
            "experience_match: pass",
            f"verification_gate: {'fail (low profile confidence — manual review required)' if verification_gate_failed else 'pass'}",
        ]
        base_percentile = 100.0
        run.shortlist_percentile = min(base_percentile, _LOW_VERIFICATION_PERCENTILE_CAP) if verification_gate_failed else base_percentile
        run.shortlist_target_percent = SHORTLIST_TARGET_PERCENT
        return run

    scores_desc = sorted((item.final_score for item in role_runs), reverse=True)
    shortlist_count = max(1, math.ceil(len(scores_desc) * (SHORTLIST_TARGET_PERCENT / 100.0)))

    # Rank uses tiebreaker tuple: final_score → trajectory (experience) → impact (projects) → technical
    run_key = _run_sort_key(run)
    better_count = sum(1 for item in role_runs if _run_sort_key(item) > run_key)
    rank = better_count + 1
    raw_percentile = (1.0 - ((rank - 1) / len(scores_desc))) * 100.0

    stack_value = _find_dimension_evidence(run, "tech_stack_match:")
    stack_match = re.match(r"(\d+)\s*/\s*(\d+)", stack_value)
    if stack_match:
        matched = int(stack_match.group(1))
        required = int(stack_match.group(2))
        stack_ratio = (matched / required) if required else 1.0
        tech_stack_met = stack_ratio >= 0.5
        stack_criteria = (
            f"tech_stack_match: {'pass' if tech_stack_met else 'fail'} ({matched}/{required})"
        )
    else:
        tech_stack_met = True
        stack_criteria = "tech_stack_match: pass (not specified)"

    experience_value = _find_dimension_evidence(run, "experience_match:")
    experience_match = re.search(r"([0-9]+(?:\.[0-9]+)?)y\s+vs\s+required\s+([0-9]+(?:\.[0-9]+)?)y", experience_value)
    if experience_match:
        candidate_years = float(experience_match.group(1))
        required_years = float(experience_match.group(2))
        experience_met = candidate_years >= required_years
        experience_criteria = (
            f"experience_match: {'pass' if experience_met else 'fail'} "
            f"({candidate_years:.1f}y/{required_years:.1f}y)"
        )
    else:
        experience_met = True
        experience_criteria = "experience_match: pass (not specified)"

    high_score_gate_met = run.final_score >= SHORTLIST_MIN_SCORE
    criteria_met = high_score_gate_met and not verification_gate_failed

    run.shortlisted = criteria_met
    run.shortlist_criteria_met = criteria_met
    run.shortlist_criteria = [
        f"high_score_gate: {'pass' if high_score_gate_met else 'fail'} ({run.final_score}/{SHORTLIST_MIN_SCORE})",
        stack_criteria,
        experience_criteria,
        f"verification_gate: {'fail (low profile confidence — manual review required)' if verification_gate_failed else 'pass'}",
    ]
    # Cap percentile when verification is low so the displayed rank is consistent.
    effective_percentile = min(raw_percentile, _LOW_VERIFICATION_PERCENTILE_CAP) if verification_gate_failed else raw_percentile
    run.shortlist_percentile = round(effective_percentile, 1)
    run.shortlist_target_percent = SHORTLIST_TARGET_PERCENT
    return run


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "database": str(DB_PATH),
        "vector_memory": memory.mode,
        "llm_provider": LLM_PROVIDER,
        "llm_model": BEDROCK_MODEL_ID if LLM_PROVIDER == "bedrock" else OPENAI_MODEL,
        "llm_configured": (
            bool(
                BEDROCK_MODEL_ID
                and AWS_REGION
                and (
                    os.getenv("AWS_BEARER_TOKEN_BEDROCK")
                    or os.getenv("AWS_ACCESS_KEY_ID")
                    or os.getenv("AWS_PROFILE")
                    or os.getenv("AWS_SESSION_TOKEN")
                    or os.getenv("AWS_WEB_IDENTITY_TOKEN_FILE")
                    or os.getenv("AWS_CONTAINER_CREDENTIALS_RELATIVE_URI")
                    or os.getenv("AWS_CONTAINER_CREDENTIALS_FULL_URI")
                    or os.getenv("AWS_EC2_METADATA_DISABLED") != "true"
                )
            )
            if LLM_PROVIDER == "bedrock"
            else bool(os.getenv("OPENAI_API_KEY"))
        ),
        "bedrock_bearer_configured": bool(os.getenv("AWS_BEARER_TOKEN_BEDROCK")),
        "bedrock_region": AWS_REGION if LLM_PROVIDER == "bedrock" else None,
        "openai_configured": bool(os.getenv("OPENAI_API_KEY")),
        "mock_data": SEED_MOCK_DATA,
    }


@app.get("/api/roles", response_model=list[Role])
def list_roles():
    return store.list_roles()


@app.post("/api/roles/upload", response_model=RoleUploadResponse)
async def upload_role(file: UploadFile = File(...)):
    text = await extract_upload_text(file, "job description")
    role = parse_job_description_text(text, file.filename or "job_description.txt")
    store.save_role(role)
    return RoleUploadResponse(role=role)


@app.post("/api/roles/{role_id}/close", response_model=RoleCloseResponse)
def close_role(role_id: str, purge_applicants: bool = True):
    role = store.get_role(role_id)
    if not role:
        raise HTTPException(status_code=404, detail="Role not found.")

    role.is_open = False
    store.save_role(role)

    removed = {
        "applications_removed": 0,
        "candidates_removed": 0,
        "analyses_removed": 0,
    }
    if purge_applicants:
        removed = store.purge_role_workday_applicants(role_id)

    return RoleCloseResponse(
        role=role,
        purge_applicants=purge_applicants,
        applications_removed=removed["applications_removed"],
        candidates_removed=removed["candidates_removed"],
        analyses_removed=removed["analyses_removed"],
    )


@app.get("/api/candidates", response_model=list[Candidate])
def list_candidates():
    return store.list_candidates()


@app.get("/api/workday/applications", response_model=list[WorkdayApplication])
def list_workday_applications():
    return store.list_applications()


@app.get("/api/candidates/{candidate_id}", response_model=Candidate)
def get_candidate(candidate_id: str):
    candidate = store.get_candidate(candidate_id)
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found.")
    return candidate


@app.delete("/api/candidates/{candidate_id}")
def delete_candidate(candidate_id: str):
    candidate = store.get_candidate(candidate_id)
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found.")
    store.delete_candidate(candidate_id)
    return {"id": candidate_id, "deleted": True}


def _extract_username(url: str, domain: str) -> Optional[str]:
    cleaned = url.strip().rstrip("/")
    if domain == "linkedin.com":
        pattern = r"(?:https?://)?(?:[a-z]{2,3}\.)?(?:www\.)?linkedin\.com/in/([^/?#\s]+)"
    elif domain == "github.com":
        pattern = r"(?:https?://)?(?:www\.)?github\.com/([^/?#\s]+)"
    elif domain == "leetcode.com":
        pattern = r"(?:https?://)?(?:www\.)?leetcode\.com/(?:u/)?([^/?#\s]+)"
    else:
        pattern = rf"(?:https?://)?(?:www\.)?{re.escape(domain)}/([^/?#\s]+)"
    match = re.search(pattern, cleaned, re.I)
    return match.group(1) if match else None


def _extract_leetcode_username_from_text(resume_text: str) -> Optional[str]:
    if not resume_text:
        return None
    patterns = [
        r"(?:https?://)?(?:www\.)?leetcode\.com/(?:u/)?([A-Za-z0-9_-]{2,40})",
        r"leetcode(?:\s*username)?\s*[:\-]\s*([A-Za-z0-9_-]{2,40})",
    ]
    for pattern in patterns:
        match = re.search(pattern, resume_text, re.I)
        if match:
            return match.group(1)
    return None


def _extract_github_username_from_text(resume_text: str) -> Optional[str]:
    if not resume_text:
        return None
    patterns = [
        r"(?:https?://)?(?:www\.)?github\.com/([A-Za-z0-9_.-]{2,40})",
        r"github(?:\s*username)?\s*[:\-]\s*([A-Za-z0-9_.-]{2,40})",
        r"(?:^|\s|/)github\s*([A-Za-z0-9_.-]{2,40})\b",
        r"(?:^|\s|/)github([A-Za-z0-9_.-]{2,40})\b",
    ]
    for pattern in patterns:
        match = re.search(pattern, resume_text, re.I)
        if match:
            username = match.group(1).strip("/.-_")
            if username:
                return username
    return None


def _extract_linkedin_username_from_text(resume_text: str) -> Optional[str]:
    if not resume_text:
        return None
    patterns = [
        r"(?:https?://)?(?:[a-z]{2,3}\.)?(?:www\.)?linkedin\.com/in/([A-Za-z0-9_-]{2,80})",
        r"linkedin(?:\s*username)?\s*[:\-]\s*([A-Za-z0-9_-]{2,80})",
        r"(?:^|\s|/)linkedin\s*([A-Za-z0-9_-]{2,80})\b",
        r"(?:^|\s|/)linkedin([A-Za-z0-9_-]{2,80})\b",
    ]
    for pattern in patterns:
        match = re.search(pattern, resume_text, re.I)
        if match:
            username = match.group(1).strip("/.-_")
            if username:
                return username
    return None


def _normalize_token(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (value or "").lower())


def _name_tokens(name: str) -> set[str]:
    return {
        token
        for token in re.split(r"[^a-z0-9]+", (name or "").lower())
        if len(token) >= 2
    }


def _extract_claimed_count(resume_text: str, keyword_pattern: str) -> Optional[int]:
    if not resume_text:
        return None
    match = re.search(rf"(\d{{1,5}})\+?\s*(?:{keyword_pattern})", resume_text, re.I)
    if not match:
        return None
    try:
        return int(match.group(1))
    except Exception:
        return None


SKILL_ALIASES = {
    "reactjs": "react",
    "react js": "react",
    "spring boot": "spring",
    "springboot": "spring",
    "nodejs": "node.js",
    "gcp": "google cloud",
    "google cloud platform": "google cloud",
    "cpp": "c++",
    "python3": "python",
    "react.js": "react",
    "spring framework": "spring",
    "ml": "machine learning",
    "c/c++": "c++",
    "c / c++": "c++",
    "c & c++": "c++",
}


# Agent-style inference rules: if evidence contains key, related skills get partial credit.
SKILL_INFERENCE_RULES = {
    "python": {"flask", "django", "fastapi", "machine learning", "nlp"},
    "java": {"spring", "spring boot"},
    "javascript": {"react"},
    "typescript": {"react"},
    "jupyter notebook": {"machine learning", "nlp"},
    "mysql": {"sql"},
    "google cloud": {"gcp"},
    "github": {"git"},
    "leetcode": {"git"},
}


def _canonical_skill(value: str) -> str:
    raw = (value or "").strip().lower()
    if not raw:
        return ""
    compact = re.sub(r"\s+", " ", raw)
    compact = compact.replace("-", " ")
    compact = re.sub(r"\s+", " ", compact).strip()
    return SKILL_ALIASES.get(compact, compact)


def _extract_claimed_skills(candidate: Candidate) -> set[str]:
    """Extract skills from candidate's resume and profile"""
    claimed_skills = set()
    
    # Extract from skills list
    if candidate.skills:
        claimed_skills.update({_canonical_skill(s) for s in candidate.skills if _canonical_skill(s)})
    
    # Extract from resume text (common skill patterns)
    if candidate.resume_text:
        skill_patterns = [
            r"\b(python|java|javascript|typescript|c\+\+|c#|go|rust|ruby|php|swift|kotlin)\b",
            r"\b(react|vue|angular|svelte|next\.js|nuxt)\b",
            r"\b(node\.js|express|django|flask|spring|fastapi)\b",
            r"\b(aws|azure|gcp|docker|kubernetes|terraform)\b",
            r"\b(postgresql|mysql|mongodb|redis|elasticsearch)\b",
            r"\b(git|ci/cd|jenkins|gitlab|github actions)\b",
        ]
        
        for pattern in skill_patterns:
            matches = re.findall(pattern, candidate.resume_text, re.I)
            claimed_skills.update({_canonical_skill(m) for m in matches if _canonical_skill(m)})
    
    return claimed_skills


def _extract_github_skills(repos_data: list) -> set[str]:
    """Extract technologies from GitHub repositories"""
    github_skills = set()
    
    common_langs = {
        "python", "javascript", "typescript", "java", "c++", "c#", "go", "rust",
        "ruby", "php", "swift", "kotlin", "scala", "haskell", "r", "julia",
    }
    common_frameworks = {
        "react", "vue", "angular", "svelte", "django", "flask", "fastapi",
        "express", "spring", "rails", "laravel", "next.js", "nuxt",
    }
    common_tools = {
        "aws", "azure", "gcp", "docker", "kubernetes", "terraform",
        "postgresql", "mysql", "mongodb", "redis", "elasticsearch",
        "git", "ci/cd", "jenkins", "gitlab", "github actions",
    }
    
    all_skills = common_langs | common_frameworks | common_tools
    
    for repo in repos_data:
        if isinstance(repo, dict):
            # Check language field
            lang = str(repo.get("language") or "").lower()
            if lang and lang in all_skills:
                github_skills.add(lang)
            
            # Check description and README for skills
            description = (repo.get("description") or "").lower()
            for skill in all_skills:
                if skill in description:
                    github_skills.add(skill)
    
    return github_skills


def _extract_leetcode_languages(leetcode_stats: dict) -> set[str]:
    """Extract programming languages from LeetCode stats"""
    languages = set()
    
    # LeetCode tracks submissions by language
    lang_map = {
        "python3": "python",
        "python": "python",
        "java": "java",
        "cpp": "c++",
        "c++": "c++",
        "csharp": "c#",
        "c#": "c#",
        "javascript": "javascript",
        "typescript": "typescript",
        "go": "go",
        "rust": "rust",
        "ruby": "ruby",
        "php": "php",
        "swift": "swift",
        "kotlin": "kotlin",
        "mysql": "mysql",
        "c": "c",
    }
    
    # Look for normalized language stats if available
    if isinstance(leetcode_stats, dict):
        language_stats = leetcode_stats.get("language_stats") or []
        for item in language_stats:
            if not isinstance(item, dict):
                continue
            name = str(item.get("languageName") or "").strip().lower()
            if name in lang_map:
                languages.add(lang_map[name])

    # Backward compatibility fallback
    if isinstance(leetcode_stats, dict) and not languages:
        for key in leetcode_stats.keys():
            key_lower = key.lower()
            if key_lower in lang_map:
                languages.add(lang_map[key_lower])
    
    return languages


def _verify_skills(candidate: Candidate, result: dict[str, Any]) -> dict[str, Any]:
    """Verify claimed skills against external profiles"""
    claimed_skills = _extract_claimed_skills(candidate)
    
    github_skills = set()
    leetcode_languages = set()
    
    # Extract skills from GitHub
    github_data = result.get("github")
    if github_data and isinstance(github_data, dict):
        tech_stack = github_data.get("tech_stack") or []
        if tech_stack:
            github_skills = {_canonical_skill(str(item)) for item in tech_stack if _canonical_skill(str(item))}
        else:
            repos = github_data.get("repositories", [])
            if repos:
                github_skills = {_canonical_skill(skill) for skill in _extract_github_skills(repos) if _canonical_skill(skill)}
    
    # Extract languages from LeetCode
    leetcode_data = result.get("leetcode")
    if leetcode_data and isinstance(leetcode_data, dict):
        leetcode_languages = {
            _canonical_skill(skill)
            for skill in _extract_leetcode_languages(leetcode_data)
            if _canonical_skill(skill)
        }

    direct_evidence = set(github_skills).union(leetcode_languages)
    inferred_skills: set[str] = set()

    # Platform presence implies basic VCS familiarity.
    if github_data:
        direct_evidence.add("github")
        inferred_skills.update(SKILL_INFERENCE_RULES.get("github", set()))
    if leetcode_data:
        direct_evidence.add("leetcode")
        inferred_skills.update(SKILL_INFERENCE_RULES.get("leetcode", set()))

    # Expand inferred skills based on direct evidence.
    for evidence_skill in list(direct_evidence):
        inferred_skills.update(SKILL_INFERENCE_RULES.get(evidence_skill, set()))

    # Normalize inferred values
    inferred_skills = {_canonical_skill(skill) for skill in inferred_skills if _canonical_skill(skill)}
    inferred_skills = inferred_skills - direct_evidence
    
    # Verify skills
    direct_verified_skills = claimed_skills & direct_evidence
    inferred_verified_skills = claimed_skills & inferred_skills
    verified_skills = direct_verified_skills | inferred_verified_skills
    unverified_skills = claimed_skills - verified_skills

    # Weighted score: direct verification full weight, inferred verification partial weight.
    verified_weight = len(direct_verified_skills) + (0.6 * len(inferred_verified_skills))
    verification_score = (verified_weight / len(claimed_skills) * 100) if claimed_skills else 100
    
    return {
        "claimed_skills": sorted(list(claimed_skills)),
        "verified_skills": sorted(list(verified_skills)),
        "direct_verified_skills": sorted(list(direct_verified_skills)),
        "inferred_verified_skills": sorted(list(inferred_verified_skills)),
        "unverified_skills": sorted(list(unverified_skills)),
        "github_skills": sorted(list(github_skills)),
        "leetcode_languages": sorted(list(leetcode_languages)),
        "inferred_skills": sorted(list(inferred_skills)),
        "verification_score": verification_score,
    }


def _assess_profile_match(candidate: Candidate, result: dict[str, Any]) -> dict[str, Any]:
    github = result.get("github") or {}
    linkedin = result.get("linkedin") or {}

    github_username = _normalize_token(github.get("username", ""))
    linkedin_username = _normalize_token(linkedin.get("username", ""))
    ratio = SequenceMatcher(None, github_username, linkedin_username).ratio() if github_username and linkedin_username else 0.0

    candidate_tokens = _name_tokens(candidate.name)
    github_name_tokens = _name_tokens(github.get("name", ""))
    linkedin_name_tokens = _name_tokens(linkedin.get("display_name", ""))

    github_name_match = bool(candidate_tokens and github_name_tokens and candidate_tokens.intersection(github_name_tokens))
    linkedin_name_match = bool(candidate_tokens and linkedin_name_tokens and candidate_tokens.intersection(linkedin_name_tokens))

    score = 0
    checks: list[str] = []

    if github:
        score += 20
        checks.append("GitHub profile resolved")
    if linkedin:
        score += 20
        checks.append("LinkedIn profile reachable")

    if github_username and linkedin_username:
        if github_username == linkedin_username:
            score += 30
            checks.append("GitHub and LinkedIn usernames match exactly")
        elif ratio >= 0.7:
            score += 20
            checks.append("GitHub and LinkedIn usernames are similar")
        elif ratio >= 0.45:
            score += 10
            checks.append("GitHub and LinkedIn usernames are partially similar")
        else:
            checks.append("GitHub and LinkedIn usernames differ")

    if github_name_match:
        score += 15
        checks.append("GitHub display name overlaps candidate name")
    if linkedin_name_match:
        score += 15
        checks.append("LinkedIn display name overlaps candidate name")

    score = min(score, 100)
    if score >= 80:
        level = "high"
    elif score >= 55:
        level = "medium"
    else:
        level = "low"

    return {
        "score": score,
        "level": level,
        "username_similarity": round(ratio, 2),
        "github_name_match": github_name_match,
        "linkedin_name_match": linkedin_name_match,
        "checks": checks,
    }


def _build_claim_verification(candidate: Candidate, result: dict[str, Any], role_name: Optional[str] = None) -> dict[str, Any]:
    github = result.get("github")
    linkedin = result.get("linkedin")
    leetcode = result.get("leetcode")
    profile_match = result.get("profile_match") or {}
    
    # Get role-specific requirements
    role_reqs = _infer_role_requirements(role_name)

    flags: list[str] = []
    
    # Safely get links (could be None or empty)
    links = candidate.links or []

    # GitHub verification (importance depends on role)
    github_required = role_reqs.get("github") != "not_required"
    if any("github.com" in link.url.lower() for link in links):
        if not github:
            flag_msg = "GitHub link provided but profile could not be verified."
            if role_reqs.get("github") == "critical":
                flag_msg += " Critical for this role."
            flags.append(flag_msg)
    elif github_required and role_reqs.get("github") == "critical" and not github:
        # For critical roles, missing GitHub link is a red flag
        flags.append("GitHub profile not provided. Critical for this role.")

    # LinkedIn verification (always important)
    if any("linkedin.com" in link.url.lower() for link in links) and not linkedin:
        flag_msg = "LinkedIn link provided but profile could not be verified."
        if role_reqs.get("linkedin") == "critical":
            flag_msg += " Critical for this role."
        flags.append(flag_msg)
    elif role_reqs.get("linkedin") == "critical" and not linkedin:
        flags.append("LinkedIn profile not provided. Critical for this role.")
    
    # LeetCode verification (optional for some roles)
    if any("leetcode.com" in link.url.lower() for link in links) and not leetcode:
        flag_msg = "LeetCode link provided but profile could not be verified."
        if role_reqs.get("leetcode") == "critical":
            flag_msg += " Critical for this role."
        flags.append(flag_msg)
    elif role_reqs.get("leetcode") == "critical" and not any("leetcode.com" in link.url.lower() for link in links) and not leetcode:
        flags.append("LeetCode profile not provided. Critical for this role.")

    # Profile match flag (less critical for PM roles)
    if profile_match.get("level") == "low":
        if role_reqs.get("requires_coding_platform"):
            flags.append("GitHub and LinkedIn profile signals are weakly matched.")
        else:
            # For non-coding roles (PM), be more lenient with profile matching
            flags.append("LinkedIn profile information does not strongly align with resume.")

    # GitHub activity check (only for coding-focused roles)
    if github and candidate.years_experience >= 5 and role_reqs.get("requires_coding_platform"):
        low_activity = (github.get("recent_pushes", 0) + github.get("recent_prs", 0)) < 2
        if low_activity and github.get("public_repos", 0) < 3:
            flags.append("Senior-experience claim may need manual validation due to low visible GitHub activity.")

    # LeetCode claim mismatch (only relevant for roles requiring LeetCode)
    if role_reqs.get("leetcode") in ("critical", "important"):
        claimed_leetcode = _extract_claimed_count(candidate.resume_text, r"leetcode\s*(?:problems\s*solved|solved)")
        if claimed_leetcode is not None and leetcode:
            actual = int(leetcode.get("total_solved") or 0)
            if claimed_leetcode > actual + 50:
                flags.append(
                    f"LeetCode claim mismatch: resume claims ~{claimed_leetcode}, profile shows {actual}."
                )

    # For PM roles, check LinkedIn activity instead of GitHub
    if not role_reqs.get("requires_coding_platform") and linkedin:
        # LinkedIn-based signals for PMs (display_name, title presence)
        linkedin_title = linkedin.get("title", "")
        if not linkedin_title or linkedin_title.lower() == "user":
            flags.append("LinkedIn profile should have a current title/position for PM role verification.")

    # Skill verification (if coding-focused role)
    if role_reqs.get("requires_coding_platform"):
        skill_verification = _verify_skills(candidate, result)
        unverified = skill_verification.get("unverified_skills", [])
        verification_score = skill_verification.get("verification_score", 100)
        
        if unverified and verification_score < 50:
            skills_str = ", ".join(unverified[:3])
            if len(unverified) > 3:
                skills_str += f" +{len(unverified)-3} more"
            flags.append(f"Resume claims skills ({skills_str}) but limited evidence on GitHub/LeetCode.")
        elif unverified and verification_score < 75:
            flags.append(f"Some claimed skills ({len(unverified)}) not verified on GitHub or LeetCode.")

    # Confidence calculation (adjusted for role)
    if not flags:
        confidence = "high"
    else:
        # Check if flagged items are critical to this role
        critical_flags = sum(
            1 for flag in flags 
            if "Critical for this role" in flag or "not provided" in flag
        )
        
        if critical_flags > 0:
            confidence = "low"
        elif len(flags) <= 2:
            confidence = "medium"
        else:
            confidence = "low"

    # Apply score-based confidence unless critical blockers exist.
    profile_score = int(profile_match.get("score") or 0)
    has_critical_blocker = any(
        ("Critical for this role" in flag) or ("not provided" in flag.lower())
        for flag in flags
    )
    if has_critical_blocker:
        confidence = "low"
    elif profile_score > 80:
        confidence = "high"
    elif profile_score >= 40:
        confidence = "medium"
    else:
        confidence = "low"

    return {
        "confidence": confidence,
        "flag_count": len(flags),
        "flags": flags,
        "note": f"Automated verification is probabilistic and should be followed by recruiter checks.{f' (Role: {role_name})' if role_name else ' Add role context for better assessment.'}",
    }


def _agent_profile_verification(agent_run: AnalysisRun) -> dict[str, Any]:
    return {
        "run_id": agent_run.id,
        "verdict": agent_run.verdict,
        "final_score": agent_run.final_score,
        "model_mode": agent_run.model_mode,
        "rationale": agent_run.rationale,
        "risks": agent_run.risks,
        "next_steps": agent_run.next_steps,
        "dimension_scores": [
            {
                "name": dimension.name,
                "score": dimension.score,
                "weight": dimension.weight,
                "risk": dimension.risk,
            }
            for dimension in agent_run.dimensions
        ],
    }


def _blend_agent_signal(
    verification: dict[str, Any],
    agent_verification: Optional[dict[str, Any]],
) -> dict[str, Any]:
    if not agent_verification:
        return verification

    merged = dict(verification)
    flags = list(merged.get("flags", []))
    confidence = str(merged.get("confidence") or "medium")

    verdict = str(agent_verification.get("verdict") or "")
    raw_score = agent_verification.get("final_score")
    score: Optional[int]
    if isinstance(raw_score, (int, float)):
        score = int(raw_score)
    elif isinstance(raw_score, str) and raw_score.strip().isdigit():
        score = int(raw_score.strip())
    else:
        score = None
    critical_flags = any(
        ("Critical for this role" in flag) or ("not provided" in flag.lower())
        for flag in flags
    )

    # Preserve an already-low base confidence (e.g., zero profile evidence)
    # and avoid upgrading it based on agent score alone.
    if confidence == "low":
        pass
    elif score is not None and critical_flags:
        confidence = "low"
    elif score is not None and score > 80:
        confidence = "high"
    elif score is not None and score >= 40:
        # Do not downgrade an already-high confidence from strong profile verification.
        if confidence != "high":
            confidence = "medium"
    elif score is not None:
        # Keep existing confidence unless hard blockers are present.
        if confidence == "low":
            confidence = "low"

    if verdict == "No-Hire" and confidence == "high":
        confidence = "medium"
        flags.append("A-Player agent indicates low role-fit; manual recruiter review recommended.")

    merged["confidence"] = confidence
    merged["flags"] = flags
    merged["flag_count"] = len(flags)
    merged["agent_signal"] = {
        "verdict": verdict,
        "score": score if score is not None else raw_score,
        "model_mode": agent_verification.get("model_mode"),
    }
    return merged


def _latest_runs_by_candidate(role_id: str) -> dict[str, AnalysisRun]:
    latest: dict[str, AnalysisRun] = {}
    for run in store.list_analysis_by_role(role_id):
        if run.candidate_id not in latest:
            latest[run.candidate_id] = run
    return latest


def _compact_external_context(external: dict[str, Any]) -> dict[str, Any]:
    github = external.get("github") or {}
    leetcode = external.get("leetcode") or {}
    linkedin = external.get("linkedin") or {}
    return {
        "profile_match": external.get("profile_match") or {},
        "github": {
            "username": github.get("username"),
            "repo_count": github.get("repo_count", github.get("public_repos")),
            "recent_pushes": github.get("recent_pushes"),
            "recent_prs": github.get("recent_prs"),
            "tech_stack": (github.get("tech_stack") or [])[:15],
        } if github else None,
        "leetcode": {
            "username": leetcode.get("username"),
            "total_solved": leetcode.get("total_solved"),
            "ranking": leetcode.get("ranking"),
            "language_stats": (leetcode.get("language_stats") or [])[:10],
        } if leetcode else None,
        "linkedin": {
            "username": linkedin.get("username"),
            "reachable": linkedin.get("reachable"),
            "display_name": linkedin.get("display_name"),
        } if linkedin else None,
    }


async def _collect_external_stats(candidate: Candidate) -> dict[str, Any]:
    links = candidate.links or []
    github_url = next((lnk.url for lnk in links if "github.com" in lnk.url.lower()), None)
    github_username = _extract_username(github_url, "github.com") if github_url else _extract_github_username_from_text(candidate.resume_text)
    if github_username and not github_url:
        github_url = f"https://github.com/{github_username}"
    leetcode_url = next((lnk.url for lnk in links if "leetcode.com" in lnk.url.lower()), None)
    leetcode_username = _extract_username(leetcode_url, "leetcode.com") if leetcode_url else _extract_leetcode_username_from_text(candidate.resume_text)
    linkedin_url = next((lnk.url for lnk in links if "linkedin.com" in lnk.url.lower()), None)
    linkedin_username = _extract_username(linkedin_url, "linkedin.com") if linkedin_url else _extract_linkedin_username_from_text(candidate.resume_text)
    if linkedin_username and not linkedin_url:
        linkedin_url = f"https://www.linkedin.com/in/{linkedin_username}"

    result: dict[str, Any] = {
        "github": None,
        "leetcode": None,
        "linkedin": None,
        "profile_match": {
            "score": 0,
            "level": "low",
            "username_similarity": 0.0,
            "github_name_match": False,
            "linkedin_name_match": False,
            "checks": [],
        },
    }

    try:
        import httpx

        async with httpx.AsyncClient(timeout=12.0, follow_redirects=True) as client:
            try:
                if github_url:
                    username = github_username or _extract_username(github_url, "github.com")
                    if username:
                        github_headers = {
                            "Accept": "application/vnd.github+json",
                            "User-Agent": "grabhack-verifier/1.0",
                        }
                        resp = await client.get(
                            f"https://api.github.com/users/{username}",
                            headers=github_headers,
                        )
                        if resp.status_code == 200:
                            data = resp.json()
                            events_resp = await client.get(
                                f"https://api.github.com/users/{username}/events/public?per_page=100",
                                headers=github_headers,
                            )
                            push_events = 0
                            pr_events = 0
                            if events_resp.status_code == 200:
                                for ev in events_resp.json():
                                    event_type = ev.get("type")
                                    if event_type == "PushEvent":
                                        push_events += 1
                                    elif event_type in ("PullRequestEvent", "PullRequestReviewEvent"):
                                        pr_events += 1

                            # Fetch all repositories (paginated) for complete tech stack extraction.
                            repos = []
                            page = 1
                            while True:
                                repos_resp = await client.get(
                                    f"https://api.github.com/users/{username}/repos?per_page=100&page={page}&sort=updated",
                                    headers=github_headers,
                                )
                                if repos_resp.status_code != 200:
                                    break
                                batch = repos_resp.json()
                                if not isinstance(batch, list) or not batch:
                                    break
                                repos.extend(batch)
                                if len(batch) < 100:
                                    break
                                page += 1

                            language_totals: dict[str, int] = defaultdict(int)
                            tech_stack: set[str] = set()
                            for repo in repos:
                                if not isinstance(repo, dict):
                                    continue

                                primary_lang = str(repo.get("language") or "").strip().lower()
                                if primary_lang:
                                    tech_stack.add(primary_lang)

                                for topic in (repo.get("topics") or []):
                                    topic_str = str(topic).strip().lower()
                                    if topic_str:
                                        tech_stack.add(topic_str)

                                languages_url = repo.get("languages_url")
                                if languages_url:
                                    try:
                                        lang_resp = await client.get(languages_url, headers=github_headers)
                                        if lang_resp.status_code == 200 and isinstance(lang_resp.json(), dict):
                                            for lang_name, bytes_count in lang_resp.json().items():
                                                normalized_lang = str(lang_name).strip().lower()
                                                if not normalized_lang:
                                                    continue
                                                language_totals[normalized_lang] += int(bytes_count or 0)
                                                tech_stack.add(normalized_lang)
                                    except Exception:
                                        # Ignore one-repo language failures and continue aggregation.
                                        pass

                            # Include keyword-based extraction from repo metadata as a fallback.
                            tech_stack.update(_extract_github_skills(repos))

                            result["github"] = {
                                "username": username,
                                "name": data.get("name") or username,
                                "public_repos": data.get("public_repos", 0),
                                "followers": data.get("followers", 0),
                                "following": data.get("following", 0),
                                "bio": data.get("bio") or "",
                                "recent_pushes": push_events,
                                "recent_prs": pr_events,
                                "profile_url": f"https://github.com/{username}",
                                "repo_count": len(repos),
                                "repositories": repos,
                                "language_breakdown": dict(sorted(language_totals.items(), key=lambda item: item[1], reverse=True)),
                                "tech_stack": sorted(tech_stack),
                            }
                        else:
                            # Fallback: GitHub API can fail due to rate-limit; scrape public pages for languages/stack.
                            html_resp = await client.get(
                                f"https://github.com/{username}",
                                headers={
                                    "User-Agent": (
                                        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                                        "Chrome/124.0.0.0 Safari/537.36"
                                    )
                                },
                            )
                            if html_resp.status_code == 200:
                                repos_page = await client.get(
                                    f"https://github.com/{username}?tab=repositories",
                                    headers={
                                        "User-Agent": (
                                            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                                            "AppleWebKit/537.36 (KHTML, like Gecko) "
                                            "Chrome/124.0.0.0 Safari/537.36"
                                        )
                                    },
                                )

                                repo_names: list[str] = []
                                language_totals: dict[str, int] = defaultdict(int)
                                tech_stack: set[str] = set()

                                if repos_page.status_code == 200 and repos_page.text:
                                    repo_pattern = rf'href="/{re.escape(username)}/([A-Za-z0-9_.-]+)"'
                                    for match in re.findall(repo_pattern, repos_page.text):
                                        if match not in repo_names:
                                            repo_names.append(match)

                                    # Parse language labels directly from repository listing page.
                                    page_langs = re.findall(
                                        r'itemprop="programmingLanguage"[^>]*>\s*([^<]+)\s*<',
                                        repos_page.text,
                                        re.I,
                                    )
                                    for page_lang in page_langs:
                                        normalized = str(page_lang).strip().lower()
                                        if normalized:
                                            language_totals[normalized] += 1
                                            tech_stack.add(normalized)

                                # Keep fallback lightweight to avoid UI timeouts when GitHub API is blocked.
                                # We rely on repository listing page metadata instead of fetching each repo page.

                                result["github"] = {
                                    "username": username,
                                    "name": username,
                                    "public_repos": 0,
                                    "followers": 0,
                                    "following": 0,
                                    "bio": "",
                                    "recent_pushes": 0,
                                    "recent_prs": 0,
                                    "profile_url": f"https://github.com/{username}",
                                    "repo_count": len(repo_names),
                                    "repositories": [],
                                    "language_breakdown": dict(sorted(language_totals.items(), key=lambda item: item[1], reverse=True)),
                                    "tech_stack": sorted(tech_stack),
                                    "reachable": True,
                                    "api_status": resp.status_code,
                                }
            except Exception as e:
                print(f"GitHub fetch failed: {e}")

            try:
                if leetcode_username:
                    query = """query($u:String!){matchedUser(username:$u){submitStats:submitStatsGlobal{acSubmissionNum{difficulty count}} profile{ranking} languageProblemCount{languageName problemsSolved}}}"""
                    lc_resp = await client.post(
                        "https://leetcode.com/graphql",
                        json={"query": query, "variables": {"u": leetcode_username}},
                        headers={
                            "Content-Type": "application/json",
                            "Referer": "https://leetcode.com",
                        },
                    )
                    if lc_resp.status_code == 200:
                        user = (lc_resp.json().get("data") or {}).get("matchedUser") or {}
                        stats = (user.get("submitStats") or {}).get("acSubmissionNum") or []
                        language_stats = (user.get("languageProblemCount") or [])
                        solved_map = {
                            item.get("difficulty"): item.get("count", 0)
                            for item in stats
                            if isinstance(item, dict)
                        }
                        result["leetcode"] = {
                            "username": leetcode_username,
                            "total_solved": solved_map.get("All", 0),
                            "easy": solved_map.get("Easy", 0),
                            "medium": solved_map.get("Medium", 0),
                            "hard": solved_map.get("Hard", 0),
                            "ranking": (user.get("profile") or {}).get("ranking"),
                            "language_stats": language_stats,
                            "profile_url": f"https://leetcode.com/{leetcode_username}",
                        }
            except Exception as e:
                print(f"LeetCode fetch failed: {e}")

            try:
                if linkedin_url:
                    username = linkedin_username or _extract_username(linkedin_url, "linkedin.com")
                    if username:
                        li_resp = await client.get(
                            linkedin_url,
                            headers={
                                "User-Agent": (
                                    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                                    "Chrome/124.0.0.0 Safari/537.36"
                                )
                            },
                        )
                        title = ""
                        if li_resp.text:
                            title_match = re.search(r"<title[^>]*>(.*?)</title>", li_resp.text, re.I | re.S)
                            if title_match:
                                title = re.sub(r"\s+", " ", title_match.group(1)).strip()
                        display_name = re.split(r"\s*[\-|\u2022]\s*", title, maxsplit=1)[0].strip() if title else ""
                        result["linkedin"] = {
                            "username": username,
                            "profile_url": linkedin_url,
                            "status_code": li_resp.status_code,
                            "reachable": li_resp.status_code in (200, 301, 302, 403, 999),
                            "display_name": display_name,
                            "title": title,
                        }
            except Exception as e:
                print(f"LinkedIn fetch failed: {e}")
    except Exception as e:
        import traceback
        print(f"Error in _collect_external_stats: {str(e)}")
        traceback.print_exc()

    result["profile_match"] = _assess_profile_match(candidate, result)
    return result


@app.get("/api/candidates/{candidate_id}/external-stats")
async def get_external_stats(candidate_id: str):
    candidate = store.get_candidate(candidate_id)
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found.")
    return await _collect_external_stats(candidate)


@app.get("/api/candidates/{candidate_id}/verify-claims")
async def verify_claims(candidate_id: str, role_id: Optional[str] = None):
    candidate = store.get_candidate(candidate_id)
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found.")

    # Get role title if role_id provided
    role_name = None
    role = None
    if role_id:
        role = store.get_role(role_id)
        if role:
            role_name = role.title

    external = await _collect_external_stats(candidate)
    agent_verification = None
    if role:
        try:
            run = await agent.run(candidate, role)
            agent_verification = _agent_profile_verification(run)
        except Exception as exc:
            agent_verification = {
                "error": f"A-Player agent verification failed: {exc.__class__.__name__}",
            }

    verification = _build_claim_verification(candidate, external, role_name)
    verification = _blend_agent_signal(verification, agent_verification)
    skill_verification = _verify_skills(candidate, external)

    return {
        "candidate_id": candidate.id,
        "candidate_name": candidate.name,
        "years_experience": candidate.years_experience,
        "verification": verification,
        "skill_verification": skill_verification,
        "agent_verification": agent_verification,
        "external": external,
        "role_context": role_name,
    }


@app.post("/api/compare/chat", response_model=CompareChatResponse)
async def compare_chat(request: CompareChatRequest):
    role = store.get_role(request.role_id)
    if not role:
        raise HTTPException(status_code=404, detail="Role not found.")

    unique_candidate_ids: list[str] = []
    seen: set[str] = set()
    for candidate_id in request.candidate_ids:
        normalized = (candidate_id or "").strip()
        if not normalized or normalized in seen:
            continue
        seen.add(normalized)
        unique_candidate_ids.append(normalized)

    if not unique_candidate_ids:
        raise HTTPException(status_code=400, detail="At least one candidate is required for comparison chat.")

    raw_messages = [message.model_dump() for message in request.messages]
    messages: list[dict[str, str]] = []
    for message in raw_messages[-20:]:
        role_name = str(message.get("role") or "").strip().lower()
        content = str(message.get("content") or "").strip()
        if role_name not in {"user", "assistant"}:
            continue
        if not content:
            continue
        messages.append({"role": role_name, "content": content[:3000]})

    if not any(item["role"] == "user" for item in messages):
        messages.append(
            {
                "role": "user",
                "content": "Compare these candidates for this role and recommend the best next step.",
            }
        )

    latest_runs = _latest_runs_by_candidate(role.id)
    candidate_contexts: list[dict[str, Any]] = []
    compared_candidates: list[str] = []

    for candidate_id in unique_candidate_ids:
        candidate = store.get_candidate(candidate_id)
        if not candidate:
            continue

        run = latest_runs.get(candidate_id)
        external = await _collect_external_stats(candidate)
        agent_verification = _agent_profile_verification(run) if run else None
        verification = _build_claim_verification(candidate, external, role.title)
        verification = _blend_agent_signal(verification, agent_verification)
        skill_verification = _verify_skills(candidate, external)

        candidate_contexts.append(
            {
                "candidate_id": candidate.id,
                "name": candidate.name,
                "current_role": candidate.current_role,
                "years_experience": candidate.years_experience,
                "is_referral": candidate.is_referral,
                "skills": candidate.skills[:16],
                "projects": [
                    {
                        "name": project.name,
                        "tech_used": project.tech_used[:8],
                        "url": project.url,
                    }
                    for project in candidate.projects[:4]
                ],
                "analysis": {
                    "final_score": run.final_score,
                    "verdict": run.verdict,
                    "shortlisted": run.shortlisted,
                    "shortlist_criteria": run.shortlist_criteria,
                    "rationale": run.rationale,
                    "risks": run.risks,
                    "dimension_scores": [
                        {
                            "name": dimension.name,
                            "score": dimension.score,
                            "risk": dimension.risk,
                        }
                        for dimension in run.dimensions
                    ],
                } if run else None,
                "verification": verification,
                "skill_verification": {
                    "verification_score": skill_verification.get("verification_score"),
                    "verified_skills": skill_verification.get("verified_skills", [])[:12],
                    "unverified_skills": skill_verification.get("unverified_skills", [])[:12],
                },
                "external": _compact_external_context(external),
            }
        )
        compared_candidates.append(candidate.id)

    if not candidate_contexts:
        raise HTTPException(status_code=404, detail="No valid candidates found for comparison.")

    answer = await get_compare_chat_reply(role, candidate_contexts, messages)
    return CompareChatResponse(
        role_id=role.id,
        compared_candidates=compared_candidates,
        answer=answer,
    )


@app.post("/api/candidates/upload", response_model=CandidateUploadResponse)
async def upload_candidate(file: UploadFile = File(...), is_referral: bool = Form(False)):
    text = await extract_upload_text(file)
    candidate = await parse_resume_with_agent(text)
    if not candidate:
        raise HTTPException(status_code=400, detail="Failed to parse resume. Please ensure it contains valid candidate information.")
    candidate.resume_text = text[:12000]  # Store original text
    candidate.is_referral = is_referral
    if is_referral:
        candidate.tags = ["Referral"] + [tag for tag in candidate.tags if tag.lower() != "referral"]
    store.save_candidate(candidate)
    return CandidateUploadResponse(candidate=candidate)


@app.post("/api/workday/applications", response_model=WorkdayApplicationResponse)
async def submit_workday_application(
    role_id: str = Form(...),
    candidate_name: str = Form(...),
    candidate_email: str = Form(...),
    candidate_phone: str = Form(""),
    is_referral: bool = Form(False),
    file: UploadFile = File(...),
):
    role = store.get_role(role_id)
    if not role:
        raise HTTPException(status_code=404, detail="Role not found.")
    if not role.is_open:
        raise HTTPException(status_code=409, detail="Role is filled and closed for applications.")
    if not EMAIL_PATTERN.match(candidate_email.strip()):
        raise HTTPException(status_code=400, detail="Candidate email is invalid.")

    text = await extract_upload_text(file)
    candidate = await parse_resume_with_agent(text)
    if not candidate:
        raise HTTPException(status_code=400, detail="Failed to parse resume from Workday application.")
    candidate.resume_text = text[:12000]
    candidate.id = f"workday-{uuid.uuid4().hex[:10]}"
    candidate.name = candidate_name.strip() or candidate.name
    candidate.source_type = "workday"
    candidate.is_referral = is_referral
    tags = [tag for tag in candidate.tags if tag.lower() not in ("workday", "referral")]
    if is_referral:
        candidate.tags = ["Workday", "Referral"] + tags
    else:
        candidate.tags = ["Workday"] + tags
    store.save_candidate(candidate)

    submitted_at = datetime.utcnow().isoformat()
    application_id = f"app-{uuid.uuid4().hex[:12]}"
    run = None
    status = "received"
    error_message = ""
    try:
        run = await agent.run(candidate, role)
        store.save_analysis(run)
        run = _annotate_shortlist(run)
        store.save_analysis(run)
        status = "auto_analyzed"
    except Exception as exc:
        status = "analysis_failed"
        error_message = str(exc)

    application = WorkdayApplication(
        id=application_id,
        role_id=role.id,
        candidate_id=candidate.id,
        analysis_run_id=run.id if run else None,
        status=status,
        submitted_at=submitted_at,
        candidate_name=candidate.name,
        candidate_email=candidate_email,
        candidate_phone=candidate_phone,
        error_message=error_message,
    )
    store.save_application(application)
    return WorkdayApplicationResponse(
        application=application,
        candidate=candidate,
        role=role,
        analysis_run=run,
    )


@app.post("/api/analysis/run", response_model=AnalysisRun)
async def run_analysis(request: AnalysisRequest):
    candidate = store.get_candidate(request.candidate_id)
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found.")
    role = store.get_role(request.role_id)
    if not role:
        raise HTTPException(status_code=404, detail="Role not found.")
    if not role.is_open:
        raise HTTPException(status_code=409, detail="Role is filled and closed for analysis.")

    # Collect external profile stats first so the agent can factor verification into scoring.
    external = await _collect_external_stats(candidate)
    verification = _build_claim_verification(candidate, external, role.title)
    verification_confidence: Optional[str] = str(verification.get("confidence") or "")

    # Pass verification to agent — APlayer will use it to decide the final score and verdict.
    run = await agent.run(candidate, role, verification=verification)

    store.save_analysis(run)
    run = _annotate_shortlist(run, verification_confidence=verification_confidence)
    store.save_analysis(run)
    return run


@app.get("/api/analysis/{run_id}", response_model=AnalysisRun)
def get_analysis(run_id: str):
    run = store.get_analysis(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Analysis run not found.")
    return run


@app.get("/api/architecture", response_model=ArchitectureResponse)
def architecture():
    return ArchitectureResponse(
        title="A-Player Agent Architecture",
        mermaid="""
flowchart LR
  Recruiter[Recruiter Web App] --> React[React + Vite Frontend]
  Candidate[Mock Workday Apply] --> React
  React --> FastAPI[FastAPI Backend]
  React --> JD[Uploaded Job Description]
  JD --> FastAPI
  FastAPI --> Store[(SQLite State Store)]
  FastAPI --> Application[(Application Intake)]
  Application --> Agent[Agent Workflow]
  Agent --> Parser[Resume Parser]
  Agent --> Scorecard[Seeded or Uploaded Role Scorecard]
  Agent --> Chroma[(Chroma Vector Memory)]
  Agent --> Guardrails[Claim Guardrails]
  Agent --> OpenAI[OpenAI API]
  OpenAI -. fallback .-> Mock[Deterministic Mock Reasoner]
  Chroma --> History[Mock Historical Success Patterns]
  Agent --> RunLog[Reasoning Log + Verdict]
  RunLog --> Store
  RunLog --> React
        """.strip(),
        components={
            "brain": "FastAPI agent workflow with scoring, retrieval, LLM review, and guardrails.",
            "tools": "Resume/JD parser, mock Workday intake, SQLite repository, OpenAI adapter, Chroma/local vector memory.",
            "memory": "SQLite persists applications, candidates, uploaded roles, and runs; Chroma stores mock historical hire patterns.",
            "guardrails": "Structured output, source-grounded evidence, mock-data labeling, no automated hiring decision.",
        },
    )
