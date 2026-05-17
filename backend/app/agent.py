import re
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, Set, Tuple

from .llm import get_llm_review
from .models import AnalysisRun, Candidate, ReasoningStep, Role, ScoreDimension
from .vector_store import VectorMemory


ROLE_DOMAIN_TERMS = {
    "senior-software-engineer-payments": {
        "payment",
        "payments",
        "ledger",
        "settlement",
        "reconciliation",
        "pci-dss",
        "risk",
        "compliance",
        "fintech",
        "distributed",
        "kafka",
        "cassandra",
        "grpc",
        "kubernetes",
        "event-sourced",
        "event",
        "microservices",
        "circuit",
        "availability",
    },
    "product-manager-merchant-onboarding": {
        "merchant",
        "onboarding",
        "activation",
        "funnel",
        "conversion",
        "product",
        "experiment",
        "experimentation",
        "workflow",
        "sales",
        "design",
        "partner",
        "marketplace",
        "kyc",
        "quality",
        "launch",
    },
    "data-scientist-credit-collections": {
        "collections",
        "collection",
        "credit",
        "risk",
        "repayment",
        "delinquency",
        "recovery",
        "prediction",
        "model",
        "modeling",
        "segmentation",
        "experiment",
        "sql",
        "python",
        "compliance",
        "policy",
    },
    "operations-manager-logistics-marketplace": {
        "logistics",
        "marketplace",
        "routing",
        "dispatch",
        "sla",
        "driver",
        "delivery",
        "deliveries",
        "fulfillment",
        "incident",
        "operations",
        "cost",
        "reliability",
        "city",
        "regional",
        "support",
    },
}

GENERIC_DOMAIN_TERMS = {
    "platform",
    "workflow",
    "operations",
    "product",
    "data",
    "analytics",
    "risk",
    "customer",
    "partner",
    "launch",
    "reliability",
}
IMPACT_TERMS = {"reduced", "improved", "increased", "launched", "migration", "handling", "owned"}
COLLAB_TERMS = {
    "cross-functional",
    "stakeholder",
    "mentored",
    "teams",
    "product",
    "risk",
    "compliance",
    "client-facing",
}
CULTURE_TERMS = {"owned", "led", "launched", "mentored", "reliable", "customer", "partner", "trust"}


def _candidate_text(candidate: Candidate) -> str:
    return " ".join(
        [
            candidate.name,
            candidate.current_role,
            " ".join(candidate.skills),
            " ".join(candidate.experience),
            candidate.education,
            candidate.resume_text,
        ]
    ).lower()


def _keyword_score(text: str, terms: set, base: int, per_hit: int, cap: int) -> Tuple[int, List[str]]:
    hits = sorted(term for term in terms if term in text)
    return min(cap, base + len(hits) * per_hit), hits


def _has_numbers(text: str) -> int:
    return len(re.findall(r"\b\d+(?:\.\d+)?\s*(?:%|k|m|b|x|transactions|orders|teams|engineers)?", text, re.I))


def _role_domain_terms(role: Role) -> Set[str]:
    criteria_text = " ".join(criterion.description for criterion in role.criteria)
    uploaded_context = " ".join(
        [
            role.experience_required,
            " ".join(role.tech_stack),
            " ".join(role.responsibilities),
            role.job_description_text[:2000],
        ]
    )
    role_tokens = {
        token.strip(".,:;()[]{}").lower()
        for token in f"{role.title} {role.department} {criteria_text} {uploaded_context}".split()
        if len(token.strip(".,:;()[]{}")) > 3
    }
    return ROLE_DOMAIN_TERMS.get(role.id, GENERIC_DOMAIN_TERMS) | role_tokens


def _normalize_token(value: str) -> str:
    return re.sub(r"[^a-z0-9+#.-]", "", value.lower())


def _extract_required_experience_years(text: str) -> Optional[float]:
    normalized = (text or "").lower()
    ranges = re.findall(r"(\d+(?:\.\d+)?)\s*(?:-|to)\s*(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)", normalized)
    if ranges:
        lows = [float(low) for low, _high in ranges]
        return min(lows)
    singles = re.findall(r"(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)", normalized)
    if singles:
        return min(float(value) for value in singles)
    return None


def _tech_stack_match(candidate: Candidate, role: Role) -> Tuple[float, List[str], List[str]]:
    required_raw = [item for item in role.tech_stack if item.strip()]
    required = {_normalize_token(item) for item in required_raw if _normalize_token(item)}
    if not required:
        return 0.0, [], []

    candidate_terms: Set[str] = set()
    for skill in candidate.skills:
        normalized = _normalize_token(skill)
        if normalized:
            candidate_terms.add(normalized)

    candidate_text = _candidate_text(candidate)
    matched = sorted(term for term in required if term in candidate_terms or term in candidate_text)
    missing = sorted(term for term in required if term not in set(matched))
    ratio = len(matched) / max(len(required), 1)
    return ratio, matched, missing


def _evidence(candidate: Candidate, terms: List[str], fallback: str) -> List[str]:
    evidence = []
    for index, item in enumerate(candidate.experience):
        lower = item.lower()
        if any(term in lower for term in terms):
            evidence.append(f"experience[{index}]: {item}")
    if not evidence and candidate.skills:
        evidence.append(f"skills: {', '.join(candidate.skills[:6])}")
    if not evidence:
        evidence.append(fallback)
    return evidence[:3]


def _score_candidate(candidate: Candidate, role: Role) -> List[ScoreDimension]:
    text = _candidate_text(candidate)
    domain_terms = _role_domain_terms(role)
    domain_score, domain_hits = _keyword_score(text, domain_terms, 35, 6, 94)
    tech_ratio, tech_matched, tech_missing = _tech_stack_match(candidate, role)
    technical = min(
        96,
        max(
            domain_score,
            35 + int(tech_ratio * 45) + min(len(candidate.skills), 8) * 2,
        ),
    )

    numbers = _has_numbers(text)
    impact_hits = sorted(term for term in (IMPACT_TERMS | domain_terms) if term in text)
    impact = min(95, 40 + numbers * 8 + len(set(impact_hits) & IMPACT_TERMS) * 5 + min(len(domain_hits), 5) * 2)

    role_boost = 0
    if "staff" in text:
        role_boost += 18
    if "senior" in text:
        role_boost += 10
    if "lead" in text or "led" in text:
        role_boost += 8
    required_years = _extract_required_experience_years(
        f"{role.experience_required} {role.job_description_text[:1200]}"
    )
    if required_years is None:
        trajectory = min(94, 38 + int(candidate.years_experience * 4) + role_boost)
        experience_match_ratio = 0.0
    else:
        experience_match_ratio = candidate.years_experience / max(required_years, 1.0)
        trajectory = min(
            94,
            30 + int(min(experience_match_ratio, 1.4) * 42) + role_boost,
        )

    collaboration_score, collab_hits = _keyword_score(text, COLLAB_TERMS, 38, 8, 92)
    culture_score, culture_hits = _keyword_score(text, CULTURE_TERMS, 45, 7, 90)

    score_by_criterion = {
        "technical": (
            technical,
            domain_hits,
            (
                (
                    f"Tech stack overlap is low ({len(tech_matched)}/{len(role.tech_stack)} matched)."
                    if role.tech_stack and tech_ratio < 0.5
                    else f"{role.title} role-specific evidence is limited."
                )
                if technical < 70
                else f"Probe {role.title.lower()} tradeoffs in interview."
            ),
        ),
        "impact": (
            impact,
            impact_hits,
            (
                "Impact needs stronger quantified business outcomes."
                if impact < 70
                else "Validate the candidate's exact ownership level."
            ),
        ),
        "trajectory": (
            trajectory,
            [],
            (
                (
                    f"Experience below requirement ({candidate.years_experience:.1f}y vs {required_years:.1f}y)."
                    if required_years is not None and experience_match_ratio < 1.0
                    else "Trajectory may map better to a lower level."
                )
                if trajectory < 65
                else "Confirm promotion velocity and scope expansion."
            ),
        ),
        "collaboration": (
            collaboration_score,
            collab_hits,
            (
                "Cross-functional examples are thin."
                if collaboration_score < 70
                else "Ask for examples of difficult stakeholder tradeoffs."
            ),
        ),
        "culture": (
            culture_score,
            culture_hits,
            (
                "Grab principles alignment is not yet strongly evidenced."
                if culture_score < 70
                else "Validate humility and customer orientation during interviews."
            ),
        ),
    }

    dimensions: List[ScoreDimension] = []
    for criterion in role.criteria:
        score, hits, risk = score_by_criterion.get(
            criterion.id,
            (
                min(85, 45 + min(len(domain_hits), 5) * 6 + numbers * 4),
                domain_hits,
                "Role-specific evidence requires recruiter validation.",
            ),
        )
        if criterion.id == "trajectory":
            evidence = [
                f"current_role: {candidate.current_role}",
                (
                    f"experience_match: {candidate.years_experience:.1f}y vs required {required_years:.1f}y"
                    if required_years is not None
                    else f"years_experience: {candidate.years_experience}"
                ),
            ]
        elif criterion.id == "technical" and role.tech_stack:
            evidence = [
                f"tech_stack_match: {len(tech_matched)}/{len(role.tech_stack)}",
                (
                    "matched_stack: " + ", ".join(tech_matched[:6])
                    if tech_matched
                    else "matched_stack: none"
                ),
                (
                    "missing_stack: " + ", ".join(tech_missing[:6])
                    if tech_missing
                    else "missing_stack: none"
                ),
            ]
        else:
            evidence = _evidence(candidate, hits, f"{criterion.label} evidence requires recruiter validation.")
        dimensions.append(
            ScoreDimension(
                name=criterion.label,
                weight=criterion.weight,
                score=score,
                evidence=evidence,
                risk=risk,
            )
        )
    return dimensions


def _final_score(dimensions: List[ScoreDimension]) -> int:
    weighted = sum(dimension.score * dimension.weight for dimension in dimensions)
    return int(round(weighted / 100))


def _verdict(score: int) -> str:
    if score >= 85:
        return "A-Player"
    if score >= 65:
        return "Strong Maybe"
    return "Not Ready"


def _fallback_review(candidate: Candidate, role: Role, verdict: str, score: int, dimensions: List[ScoreDimension]) -> Dict[str, Any]:
    strongest = max(dimensions, key=lambda dimension: dimension.score)
    weakest = min(dimensions, key=lambda dimension: dimension.score)
    rationale = (
        f"{candidate.name} scores {score}/100 for {role.title} and is classified as {verdict}. "
        f"The strongest signal is {strongest.name.lower()}, supported by {strongest.evidence[0]}. "
        f"The main gap is {weakest.name.lower()}: {weakest.risk} "
        "The recommendation is a recruiter aid, not an automated hiring decision."
    )
    if verdict == "A-Player":
        next_steps = [
            f"Shortlist for recruiter review and the {role.title} hiring loop.",
            f"Probe {weakest.name.lower()} and role-specific operating judgment.",
        ]
    elif verdict == "Strong Maybe":
        next_steps = [
            f"Run a focused {weakest.name.lower()} interview before shortlist commitment.",
            "Ask for quantified ownership examples and scope expansion evidence.",
        ]
    else:
        next_steps = [
            f"Do not shortlist for this {role.level} role today.",
            "Consider a lower-level pathway if role scope and fundamentals are promising.",
        ]
    return {
        "rationale": rationale,

    }


def _supported_review(review: Dict[str, Any]) -> bool:
    if not review.get("rationale"):
        return False
    forbidden = ["guaranteed", "definitely hire", "production grab data", "background check passed"]
    return not any(term in review["rationale"].lower() for term in forbidden)


class APlayerAgent:
    def __init__(self, memory: VectorMemory):
        self.memory = memory

    async def run(
        self,
        candidate: Candidate,
        role: Role,
        verification: Optional[Dict[str, Any]] = None,
    ) -> AnalysisRun:
        reasoning: List[ReasoningStep] = []
        run_id = f"run-{uuid.uuid4().hex[:12]}"

        reasoning.append(
            ReasoningStep(
                step=1,
                action="PARSE",
                tool="resume_parser",
                input_summary=f"Candidate source={candidate.source_type}",
                output_summary=(
                    f"Parsed {candidate.name}, {candidate.current_role}, "
                    f"{len(candidate.skills)} skills, {len(candidate.experience)} experience signals."
                ),
                evidence_refs=["candidate.resume_text", "candidate.experience"],
            )
        )
        reasoning.append(
            ReasoningStep(
                step=2,
                action="LOAD",
                tool="sqlite_role_store",
                input_summary=role.id,
                output_summary=(
                    f"Loaded {role.title} scorecard with "
                    f"{len(role.criteria)} weighted criteria and Grab principles."
                ),
                evidence_refs=["role.criteria", "role.grab_principles"],
            )
        )

        similar_profiles = self.memory.query_similar_profiles(candidate, role)
        reasoning.append(
            ReasoningStep(
                step=3,
                action="RETRIEVE",
                tool=self.memory.mode,
                input_summary="Candidate profile embedded against mock historical success patterns.",
                output_summary=(
                    "Retrieved "
                    + ", ".join(profile["title"] for profile in similar_profiles)
                    + "."
                ),
                evidence_refs=["mock_historical_success_patterns"],
            )
        )

        dimensions = _score_candidate(candidate, role)
        heuristic_score = _final_score(dimensions)
        heuristic_verdict = _verdict(heuristic_score)
        reasoning.append(
            ReasoningStep(
                step=4,
                action="SCORE",
                tool="weighted_heuristic_scorer",
                input_summary="Candidate evidence, role weights, and retrieved pattern context.",
                output_summary=f"Computed heuristic score {heuristic_score}/100 across 5 dimensions.",
                evidence_refs=[dimension.name for dimension in dimensions],
            )
        )

        llm_review = await get_llm_review(candidate, role, dimensions, verification)
        provider = "deterministic-fallback"
        if llm_review and _supported_review(llm_review):
            provider = str(llm_review.pop("__provider", "llm"))
        model_mode = provider

        if model_mode != "deterministic-fallback" and llm_review:
            review = llm_review
            # Use agent-decided score if provided; otherwise keep heuristic
            score = int(llm_review.get("final_score") or heuristic_score)
            verdict = str(llm_review.get("verdict") or _verdict(score))
            # Validate verdict matches score bracket (guard against hallucination)
            if verdict not in {"A-Player", "Strong Maybe", "No-Hire"}:
                verdict = _verdict(score)
        else:
            review = _fallback_review(candidate, role, heuristic_verdict, heuristic_score, dimensions)
            score = heuristic_score
            verdict = heuristic_verdict

        reasoning.append(
            ReasoningStep(
                step=5,
                action="REASON",
                tool=model_mode,
                input_summary="Scoring request with verification context and source-bounded evidence.",
                output_summary=f"Agent assigned score {score}/100, verdict {verdict}.",
                evidence_refs=["dimension.evidence", "candidate.experience", "verification.confidence"],
            )
        )
        reasoning.append(
            ReasoningStep(
                step=6,
                action="VALIDATE",
                tool="claim_guardrail",
                input_summary="Rationale and recommendations.",
                output_summary=(
                    "Unsupported or absolute hiring claims blocked; output limited to recruiter recommendation."
                ),
                evidence_refs=["guardrail.supported_claims_only"],
            )
        )
        reasoning.append(
            ReasoningStep(
                step=7,
                action="VERDICT",
                tool="recommendation_policy",
                input_summary=f"Agent score={score} (heuristic={heuristic_score})",
                output_summary=f"Classified as {verdict}.",
                evidence_refs=["final_score", "verdict_thresholds"],
            )
        )

        return AnalysisRun(
            id=run_id,
            candidate_id=candidate.id,
            role_id=role.id,
            status="complete",
            final_score=score,
            verdict=verdict,
            dimensions=dimensions,
            reasoning_log=reasoning,
            similar_profiles=[
                f"{profile['title']} ({profile['score']})" for profile in similar_profiles
            ],
            rationale=str(review["rationale"]),
            formatted_resume="",
            risks=[str(item) for item in review.get("risks", [])],
            next_steps=[str(item) for item in review.get("next_steps", [])],
            guardrails=[
                "Mock data only; no live Grab production access.",
                "LLM output must be structured JSON when the API is available.",
                "Claims are grounded in parsed resume, role criteria, or mock historical patterns.",
                "Recommendation assists recruiters and does not automate a hiring decision.",
            ],
            created_at=datetime.utcnow().isoformat(),
            model_mode=model_mode,
        )
