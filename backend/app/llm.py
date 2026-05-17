import asyncio
import json
import logging
import os
from typing import Any, Dict, List, Optional

from .config import (
    APLAYER_AGENT_URL,
    APLAYER_API_KEY,
    APLAYER_USER_ID,
    AWS_REGION,
    BEDROCK_MODEL_ID,
    LLM_PROVIDER,
    OPENAI_MODEL,
)
from .models import Candidate, Role, ScoreDimension


logger = logging.getLogger(__name__)
SYSTEM_PROMPT = (
    "You produce concise, evidence-grounded hiring analysis for a mock A-Player "
    "identification agent. You do not expose hidden chain-of-thought; you summarize "
    "auditable reasoning steps. Return only JSON."
)

COMPARE_SYSTEM_PROMPT = (
    "You are CompareCopilot, an expert recruiting analyst AI. "
    "You compare candidates for a specific role using only the supplied structured context. "
    "Context includes: role requirements, each candidate's profile, agent verdict "
    "(final_score, verdict, dimension_scores, rationale, risks, shortlisted status), "
    "profile verification confidence, skill verification scores, and external platform signals. "
    "RULES: "
    "1. Ground every claim in candidate name + a specific data field from context. "
    "2. Never invent metrics, employers, credentials, or outcomes not in the context. "
    "3. When ranking, always show a numbered list with concrete reasoning per candidate. "
    "4. When asked about verification risk, cite flags and confidence levels. "
    "5. When asked for an interview recommendation, cite dimension scores and shortlist status. "
    "6. Keep answers concise, structured, and decision-useful. "
    "7. If the user asks a follow-up question, answer it directly using prior conversation context. "
    "8. Do NOT say the same thing twice across conversation turns. "
    "Respond with plain text (not JSON). Be direct and analytical."
)


def _build_aplayer_auth_header(api_key: str) -> str:
    """Accept either raw key or an already-prefixed value."""
    normalized = (api_key or "").strip().strip('"').strip("'")
    if normalized.lower().startswith("api-key "):
        return normalized
    return f"api-key {normalized}"


def _build_aplayer_prompt(
    candidate: Candidate,
    role: Role,
    dimensions: List[ScoreDimension],
    verification: Optional[Dict[str, Any]] = None,
) -> str:
    dimension_lines = "\n".join(
        f"- {d.name} (weight {d.weight}%): initial_heuristic={d.score}/100; evidence={d.evidence}; risk={d.risk}"
        for d in dimensions
    )
    verification_section = ""
    if verification:
        confidence = str(verification.get("confidence") or "unknown")
        flags = verification.get("flags") or []
        flag_count = verification.get("flag_count", 0)
        verification_section = (
            f"\nProfile Verification:\n"
            f"  Confidence: {confidence}\n"
            f"  Flag count: {flag_count}\n"
            + ("  Flags:\n" + "\n".join(f"  - {f}" for f in flags[:6]) if flags else "  Flags: none")
            + "\n"
        )
    projects_text = ""
    if candidate.projects:
        projects_text = "\nProjects:\n" + "\n".join(
            f"- {p.name}: {p.description} [{', '.join(p.tech_used[:5])}]"
            for p in candidate.projects[:8]
        ) + "\n"
    confidence = str((verification or {}).get("confidence") or "unknown")
    return f"""You are an AI recruiting copilot for a mock Grab hackathon prototype.
Return only valid JSON. Do not invent credentials, employers, schools, tools, awards, or outcomes.
Use only the candidate profile, role scorecard, dimension evidence, and profile verification data.

CANDIDATE:
Name: {candidate.name}
Current role: {candidate.current_role}
Years experience: {candidate.years_experience}
Education: {candidate.education}
Skills: {", ".join(candidate.skills)}
Experience:
{chr(10).join(f"- {item}" for item in candidate.experience)}
{projects_text}
TARGET ROLE:
{role.title} | {role.level} | {role.department} | {role.location}
Experience required: {role.experience_required}
Tech stack: {", ".join(role.tech_stack) or "Not specified"}
Key responsibilities:
{chr(10).join(f"- {item}" for item in role.responsibilities) or "- Not specified"}

HEURISTIC DIMENSION SCORES (use as evidence, but YOU decide the final score):
{dimension_lines}
{verification_section}
SCORING RULES:
1. Decide the final_score (0-100) based on candidate evidence, dimension signals, and verification:
   - Verification confidence "low" → cap final_score at 60, verdict MUST be "No-Hire".
   - Verification confidence "medium" → cap final_score at 79.
   - Verification confidence "high" → no cap, score freely.
2. For candidates with equal scores, favour: (a) more years of relevant experience, (b) more impactful/quantified projects, (c) broader technical understanding.
3. Verdict thresholds: "A-Player" (≥85), "Strong Maybe" (65-84), "No-Hire" (<65).
4. The verdict MUST match the final_score bracket above.

Respond with this exact JSON shape (no other text):
{{
  "final_score": <integer 0-100>,
  "verdict": "A-Player" | "Strong Maybe" | "No-Hire",
  "rationale": "3-4 sentences grounded in candidate evidence and verification data",
  "risks": ["risk 1", "risk 2"],
  "next_steps": ["next recruiting action 1", "next recruiting action 2"]
}}
""".strip()


async def _get_aplayer_review(
    candidate: Candidate,
    role: Role,
    dimensions: List[ScoreDimension],
    verification: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    if not APLAYER_USER_ID or not APLAYER_API_KEY:
        logger.info("APLAYER_USER_ID or APLAYER_API_KEY not configured; skipping APlayer agent.")
        return None

    prompt = _build_aplayer_prompt(candidate, role, dimensions, verification)

    payload = {
        "input": {
            "persistent": False,
            "expyId": "",
            "source": "",
            "conversationId": "",
            "messages": [
                {
                    "role": "user",
                    "payload": {
                        "content": prompt,
                    },
                    "context": {
                        "selectedDocuments": [],
                        "hiddenFilters": {},
                    },
                }
            ],
        }
    }

    auth_header = _build_aplayer_auth_header(APLAYER_API_KEY)

    try:
        import httpx

        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(
                APLAYER_AGENT_URL,
                json=payload,
                headers={
                    "content-type": "application/json",
                    "x-user-id": APLAYER_USER_ID,
                    "x-authentication": auth_header,
                },
            )
            resp.raise_for_status()
            raw = resp.json()
    except httpx.HTTPStatusError as exc:
        body_preview = exc.response.text[:400] if exc.response is not None else ""
        request_id = exc.response.headers.get("x-amzn-requestid", "") if exc.response is not None else ""
        error_type = exc.response.headers.get("x-amzn-errortype", "") if exc.response is not None else ""
        logger.warning(
            "APlayer agent HTTP error %s (%s) req_id=%s; falling back to next provider. Response: %s",
            exc.response.status_code if exc.response is not None else "unknown",
            error_type or "unknown",
            request_id or "unknown",
            body_preview,
        )
        return None
    except Exception as exc:
        logger.warning("APlayer agent call failed; falling back to next provider: %s", exc.__class__.__name__)
        return None

    return _extract_aplayer_result(raw)


def _extract_aplayer_result(raw: Any) -> Optional[Dict[str, Any]]:
    """Parse the APlayer agent HTTP response into the standard review dict."""
    # The agent returns content at output.payload.content
    content: str = ""
    if isinstance(raw, dict):
        # Primary shape: { "output": { "payload": { "content": "..." } } }
        content = (
            raw.get("output", {}).get("payload", {}).get("content", "")
            or raw.get("output", {}).get("message", {}).get("content", "")
            or raw.get("response", "")
            or raw.get("message", "")
            or raw.get("content", "")
            or ""
        )
        if isinstance(content, list):
            content = " ".join(
                block.get("text", "") if isinstance(block, dict) else str(block)
                for block in content
            )
    content = str(content).strip()
    if not content:
        logger.warning("APlayer agent returned empty content.")
        return None

    data = _parse_review_json(content)
    if not data:
        logger.warning("APlayer agent response could not be parsed as JSON; falling back.")
        return None

    data["__provider"] = "aplayer"
    return data


def _build_prompt(candidate: Candidate, role: Role, dimensions: List[ScoreDimension]) -> str:
    dimension_lines = "\n".join(
        f"- {dimension.name}: {dimension.score}/100; evidence={dimension.evidence}; risk={dimension.risk}"
        for dimension in dimensions
    )
    return f"""
You are an AI recruiting copilot for a mock Grab hackathon prototype.
Return only valid JSON. Do not invent credentials, employers, schools, tools, awards, or outcomes.
Use only the candidate profile, role scorecard, and supplied score evidence.

Candidate:
Name: {candidate.name}
Current role: {candidate.current_role}
Years experience: {candidate.years_experience}
Education: {candidate.education}
Skills: {", ".join(candidate.skills)}
Experience:
{chr(10).join(f"- {item}" for item in candidate.experience)}

Target role:
{role.title}, {role.level}, {role.department}, {role.location}
Experience required: {role.experience_required}
Tech stack: {", ".join(role.tech_stack) or "Not specified"}
Key responsibilities:
{chr(10).join(f"- {item}" for item in role.responsibilities) or "- Not specified"}

Weighted dimensions:
{dimension_lines}

Respond with this JSON shape:
{{
  "rationale": "3-4 sentences grounded in evidence",
  "risks": ["risk 1", "risk 2"],
  "next_steps": ["next recruiting action 1", "next recruiting action 2"]
}}
""".strip()


def _parse_review_json(content: str) -> Optional[Dict[str, Any]]:
    try:
        data = json.loads(content)
    except json.JSONDecodeError:
        start = content.find("{")
        end = content.rfind("}")
        if start == -1 or end == -1 or end <= start:
            return None
        try:
            data = json.loads(content[start : end + 1])
        except json.JSONDecodeError:
            return None
    if not isinstance(data, dict):
        return None
    if not isinstance(data.get("rationale"), str):
        return None
    if not isinstance(data.get("risks"), list):
        data["risks"] = []
    if not isinstance(data.get("next_steps"), list):
        data["next_steps"] = []
    # Normalise optional score/verdict fields from the LLM
    raw_score = data.get("final_score")
    if isinstance(raw_score, (int, float)):
        data["final_score"] = max(0, min(100, int(round(raw_score))))
    elif isinstance(raw_score, str) and raw_score.strip().lstrip("-").isdigit():
        data["final_score"] = max(0, min(100, int(raw_score.strip())))
    else:
        data.pop("final_score", None)  # will fall back to heuristic
    valid_verdicts = {"A-Player", "Strong Maybe", "No-Hire"}
    if data.get("verdict") not in valid_verdicts:
        data.pop("verdict", None)
    return data


async def _get_openai_review(
    candidate: Candidate,
    role: Role,
    dimensions: List[ScoreDimension],
    verification: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    if not os.getenv("OPENAI_API_KEY"):
        logger.info("OPENAI_API_KEY is not configured; using deterministic fallback.")
        return None

    try:
        from openai import AsyncOpenAI
    except Exception as exc:
        logger.warning("OpenAI SDK import failed; using deterministic fallback: %s", exc.__class__.__name__)
        return None

    try:
        client = AsyncOpenAI()
        response = await client.chat.completions.create(
            model=os.getenv("OPENAI_MODEL", OPENAI_MODEL),
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": _build_aplayer_prompt(candidate, role, dimensions, verification)},
            ],
            temperature=0.2,
        )
        content = response.choices[0].message.content or "{}"
        data = _parse_review_json(content)
        if not data:
            logger.warning("OpenAI response did not include a valid rationale; using deterministic fallback.")
            return None
        data["__provider"] = "openai"
        return data
    except Exception as exc:
        logger.warning("OpenAI review failed; using deterministic fallback: %s", exc.__class__.__name__)
        return None


def _bedrock_converse(prompt: str, verification: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    try:
        import boto3
        from botocore.config import Config
    except Exception as exc:
        logger.warning("boto3 import failed; using deterministic fallback: %s", exc.__class__.__name__)
        return None

    try:
        config_kwargs = {}
        # Only use bearer auth if token is explicitly provided
        if os.getenv("AWS_BEARER_TOKEN_BEDROCK"):
            config_kwargs["auth_scheme_preference"] = "bearer"
        client = boto3.client(
            "bedrock-runtime",
            region_name=AWS_REGION,
            config=Config(**config_kwargs) if config_kwargs else None,
        )
        
        # Build the messages - prepend system message to user message for inference profiles
        is_inference_profile = BEDROCK_MODEL_ID.startswith("arn:aws:bedrock:")
        if is_inference_profile:
            # Inference profiles: system message goes in the prompt text
            full_prompt = f"{SYSTEM_PROMPT}\n\n{prompt}"
            messages = [
                {
                    "role": "user",
                    "content": [{"text": full_prompt}],
                }
            ]
            converse_kwargs = {
                "modelId": BEDROCK_MODEL_ID,
                "messages": messages,
                "inferenceConfig": {
                    "temperature": 0.2,
                    "maxTokens": 1000,
                },
            }
        else:
            # Regular models: use system parameter
            converse_kwargs = {
                "modelId": BEDROCK_MODEL_ID,
                "system": [{"text": SYSTEM_PROMPT}],
                "messages": [
                    {
                        "role": "user",
                        "content": [{"text": prompt}],
                    }
                ],
                "inferenceConfig": {
                    "temperature": 0.2,
                    "maxTokens": 1000,
                },
            }
        
        response = client.converse(**converse_kwargs)
        blocks = response.get("output", {}).get("message", {}).get("content", [])
        content = "".join(block.get("text", "") for block in blocks)
        data = _parse_review_json(content)
        if not data:
            logger.warning("Bedrock response did not include valid JSON; using deterministic fallback.")
            return None
        data["__provider"] = "bedrock"
        return data
    except Exception as exc:
        error_code = getattr(exc, "response", {}).get("Error", {}).get("Code")
        error_message = getattr(exc, "response", {}).get("Error", {}).get("Message")
        if error_code or error_message:
            logger.warning(
                "Bedrock review failed; using deterministic fallback: %s: %s",
                error_code or exc.__class__.__name__,
                error_message or "No error message returned.",
            )
        else:
            logger.warning("Bedrock review failed; using deterministic fallback: %s", exc.__class__.__name__)
        return None


async def _get_bedrock_review(
    candidate: Candidate,
    role: Role,
    dimensions: List[ScoreDimension],
    verification: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    if not BEDROCK_MODEL_ID:
        logger.info("BEDROCK_MODEL_ID is not configured; using deterministic fallback.")
        return None
    prompt = _build_aplayer_prompt(candidate, role, dimensions, verification)
    return await asyncio.to_thread(_bedrock_converse, prompt)


def _build_resume_parsing_prompt(resume_text: str) -> str:
    """Build prompt for agent to parse resume into structured Candidate data."""
    return f"""Parse the following resume and extract structured candidate information.
Return ONLY valid JSON with no additional text.

Resume:
{resume_text}

Respond with this exact JSON shape (extract only what is clearly present in the resume):
{{
  "name": "Full name",
  "current_role": "Current job title",
  "years_experience": 5.0,
  "skills": ["Skill1", "Skill2", "Skill3"],
  "experience": ["Work experience bullet 1 (company/role achievements)", "Work experience bullet 2"],
  "projects": [
    {{
      "name": "Project name",
      "description": "Short description of what the project does",
      "tech_used": ["Python", "React"],
      "url": "https://github.com/... or empty string"
    }}
  ],
  "education": "Education details",
  "links": [
    {{"name": "LinkedIn", "url": "https://linkedin.com/in/..."}},
    {{"name": "GitHub", "url": "https://github.com/..."}}
  ]
}}

Important:
- "experience" should contain WORK experience bullets (jobs, roles, achievements at companies).
- "projects" should contain PERSONAL or ACADEMIC projects the candidate has built (separate from work history).
- If no projects are found, return an empty array for projects.
""".strip()


async def parse_resume_with_agent(resume_text: str) -> Optional[Candidate]:
    """Use LLM agent to intelligently parse resume and extract structured candidate data."""
    if not resume_text or not resume_text.strip():
        logger.warning("Empty resume text provided to agent parser.")
        return None
    
    prompt = _build_resume_parsing_prompt(resume_text)
    
    # Try APlayer first if configured
    if APLAYER_USER_ID and APLAYER_API_KEY:
        result = await _parse_resume_with_aplayer(prompt)
        if result:
            return result
    
    # Fallback to Bedrock
    if BEDROCK_MODEL_ID:
        result = await _parse_resume_with_bedrock(prompt)
        if result:
            return result
    
    # Fallback to OpenAI
    result = await _parse_resume_with_openai(prompt)
    if result:
        return result
    
    logger.warning("All LLM providers failed for resume parsing.")
    return None


async def _parse_resume_with_aplayer(prompt: str) -> Optional[Candidate]:
    """Parse resume using APlayer agent."""
    if not APLAYER_USER_ID or not APLAYER_API_KEY:
        return None
    
    payload = {
        "input": {
            "persistent": False,
            "expyId": "",
            "source": "",
            "conversationId": "",
            "messages": [
                {
                    "role": "user",
                    "payload": {"content": prompt},
                    "context": {"selectedDocuments": [], "hiddenFilters": {}},
                }
            ],
        }
    }
    
    auth_header = _build_aplayer_auth_header(APLAYER_API_KEY)
    
    try:
        import httpx
        
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(
                APLAYER_AGENT_URL,
                json=payload,
                headers={
                    "content-type": "application/json",
                    "x-user-id": APLAYER_USER_ID,
                    "x-authentication": auth_header,
                },
            )
            resp.raise_for_status()
            raw = resp.json()
    except Exception as exc:
        logger.warning("APlayer resume parsing failed: %s", exc.__class__.__name__)
        return None
    
    content = (
        raw.get("output", {}).get("payload", {}).get("content", "")
        or raw.get("output", {}).get("message", {}).get("content", "")
        or raw.get("response", "")
        or ""
    )
    
    return _extract_candidate_from_response(content)


async def _parse_resume_with_bedrock(prompt: str) -> Optional[Candidate]:
    """Parse resume using Bedrock."""
    try:
        content = await asyncio.to_thread(_bedrock_parse_resume, prompt)
        if content:
            return _extract_candidate_from_response(content)
    except Exception as exc:
        logger.warning("Bedrock resume parsing failed: %s", exc.__class__.__name__)
    
    return None


def _bedrock_parse_resume(prompt: str) -> Optional[str]:
    """Synchronous Bedrock call for resume parsing."""
    try:
        import boto3
        
        client = boto3.client("bedrock-runtime", region_name=AWS_REGION)
        response = client.converse(
            modelId=BEDROCK_MODEL_ID,
            messages=[{"role": "user", "content": [{"text": prompt}]}],
            inferenceConfig={"temperature": 0.2, "maxTokens": 1500},
        )
        blocks = response.get("output", {}).get("message", {}).get("content", [])
        return "".join(block.get("text", "") for block in blocks)
    except Exception as exc:
        logger.warning("Bedrock converse failed: %s", exc.__class__.__name__)
        return None


async def _parse_resume_with_openai(prompt: str) -> Optional[Candidate]:
    """Parse resume using OpenAI."""
    if not os.getenv("OPENAI_API_KEY"):
        return None
    
    try:
        from openai import AsyncOpenAI
        
        client = AsyncOpenAI()
        response = await client.chat.completions.create(
            model=OPENAI_MODEL,
            temperature=0.2,
            max_tokens=1500,
            messages=[{"role": "user", "content": prompt}],
        )
        content = response.choices[0].message.content or ""
        return _extract_candidate_from_response(content)
    except Exception as exc:
        logger.warning("OpenAI resume parsing failed: %s", exc.__class__.__name__)
        return None


def _extract_candidate_from_response(content: str) -> Optional[Candidate]:
    """Parse JSON response and create Candidate object."""
    import uuid
    
    try:
        # Extract JSON from content
        start = content.find("{")
        end = content.rfind("}")
        if start == -1 or end == -1:
            return None
        
        json_str = content[start:end + 1]
        data = json.loads(json_str)
        
        # Safely extract fields
        name = str(data.get("name", "Unknown Candidate")).strip() or "Unknown Candidate"
        current_role = str(data.get("current_role", "")).strip() or "Candidate"
        years_exp = float(data.get("years_experience", 0))
        skills = data.get("skills", [])
        if not isinstance(skills, list):
            skills = [str(skills)]
        skills = [str(s).strip() for s in skills if str(s).strip()][:10]
        
        experience = data.get("experience", [])
        if not isinstance(experience, list):
            experience = [str(experience)]
        experience = [str(e).strip() for e in experience if str(e).strip()][:10]

        # Parse projects separately from experience
        projects_data = data.get("projects", [])
        projects = []
        if isinstance(projects_data, list):
            from .models import Project
            for proj in projects_data:
                if isinstance(proj, dict):
                    proj_name = str(proj.get("name", "")).strip()
                    if proj_name:
                        tech = proj.get("tech_used", [])
                        if not isinstance(tech, list):
                            tech = []
                        projects.append(Project(
                            name=proj_name,
                            description=str(proj.get("description", "")).strip(),
                            tech_used=[str(t).strip() for t in tech if str(t).strip()],
                            url=str(proj.get("url", "")).strip(),
                        ))

        education = str(data.get("education", "")).strip() or "Not specified"
        
        links_data = data.get("links", [])
        links = []
        if isinstance(links_data, list):
            for link_item in links_data:
                if isinstance(link_item, dict):
                    link_name = str(link_item.get("name", "")).strip()
                    link_url = str(link_item.get("url", "")).strip()
                    if link_name and link_url:
                        from .models import Link
                        links.append(Link(name=link_name, url=link_url))
        
        from .models import Link as LinkModel
        
        return Candidate(
            id=f"upload-{uuid.uuid4().hex[:10]}",
            name=name,
            current_role=current_role,
            years_experience=years_exp,
            skills=skills,
            experience=experience,
            projects=projects,
            education=education,
            source_type="uploaded",
            tags=skills[:3],
            links=links,
            resume_text="",
        )
    except Exception as exc:
        logger.warning("Failed to extract candidate from agent response: %s", exc.__class__.__name__)
        return None


async def get_llm_review(
    candidate: Candidate,
    role: Role,
    dimensions: List[ScoreDimension],
    verification: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    # 1. Try the external APlayer agent first
    result = await _get_aplayer_review(candidate, role, dimensions, verification)
    if result:
        return result

    # 2. Fall back to configured LLM provider
    if LLM_PROVIDER == "bedrock":
        return await _get_bedrock_review(candidate, role, dimensions, verification)
    if LLM_PROVIDER == "openai":
        return await _get_openai_review(candidate, role, dimensions, verification)

    logger.warning("Unknown LLM_PROVIDER=%s; using deterministic fallback.", LLM_PROVIDER)
    return None


def _normalize_compare_messages(messages: List[Dict[str, str]]) -> List[Dict[str, str]]:
    normalized: List[Dict[str, str]] = []
    for message in messages[-20:]:
        role = str(message.get("role") or "").strip().lower()
        content = str(message.get("content") or "").strip()
        if role not in {"user", "assistant"}:
            continue
        if not content:
            continue
        normalized.append({"role": role, "content": content[:3000]})
    return normalized


def _build_compare_user_prompt(role: Role, candidate_contexts: List[Dict[str, Any]], messages: List[Dict[str, str]]) -> str:
    recent_messages = _normalize_compare_messages(messages)
    latest_question = "Compare these candidates for this role and recommend the best next action."
    if any(item.get("role") == "user" for item in recent_messages):
        for item in reversed(recent_messages):
            if item.get("role") == "user":
                latest_question = item["content"]
                break
    else:
        recent_messages.append({"role": "user", "content": latest_question})

    # Build readable text context instead of raw JSON blob for better LLM comprehension
    role_section = (
        f"ROLE: {role.title} | {role.level} | {role.department} | {role.location}\n"
        f"Experience required: {role.experience_required}\n"
        f"Tech stack: {', '.join(role.tech_stack) or 'Not specified'}\n"
        f"Responsibilities: {'; '.join(role.responsibilities[:5]) or 'Not specified'}"
    )

    candidate_sections = []
    for idx, candidate in enumerate(candidate_contexts, 1):
        analysis = candidate.get("analysis") or {}
        verification = candidate.get("verification") or {}
        skill_ver = candidate.get("skill_verification") or {}
        external = candidate.get("external") or {}
        github = external.get("github") or {}
        leetcode = external.get("leetcode") or {}
        profile_match = external.get("profile_match") or {}

        dims = ", ".join(
            f"{d['name']}: {d['score']}/100"
            for d in (analysis.get("dimension_scores") or [])
        )
        flags = verification.get("flags") or []
        shortlist_criteria = analysis.get("shortlist_criteria") or []

        section = (
            f"--- CANDIDATE {idx}: {candidate.get('name')} ---\n"
            f"Current role: {candidate.get('current_role')} | Experience: {candidate.get('years_experience')}y"
            + (" | REFERRAL" if candidate.get('is_referral') else "") + "\n"
            f"Skills: {', '.join((candidate.get('skills') or [])[:12])}\n"
            f"Agent score: {analysis.get('final_score', 'N/A')} | Verdict: {analysis.get('verdict', 'N/A')}"
            f" | Shortlisted: {analysis.get('shortlisted', 'N/A')}\n"
            f"Dimension scores: {dims or 'N/A'}\n"
            f"Rationale: {analysis.get('rationale', 'N/A')}\n"
            f"Risks: {'; '.join((analysis.get('risks') or [])[:3]) or 'None'}\n"
            f"Shortlist criteria: {'; '.join(shortlist_criteria[:4]) or 'N/A'}\n"
            f"Verification confidence: {verification.get('confidence', 'N/A')}"
            f" | Flag count: {verification.get('flag_count', 0)}\n"
            + (f"Verification flags: {'; '.join(flags[:4])}\n" if flags else "")
            + f"Skill verification score: {skill_ver.get('verification_score', 'N/A')}\n"
            f"Verified skills: {', '.join((skill_ver.get('verified_skills') or [])[:8]) or 'None'}\n"
            f"Unverified skills: {', '.join((skill_ver.get('unverified_skills') or [])[:8]) or 'None'}\n"
            + (f"GitHub: {github.get('username')} | repos: {github.get('repo_count')} | recent pushes: {github.get('recent_pushes')} | tech: {', '.join((github.get('tech_stack') or [])[:8])}\n" if github else "GitHub: not found\n")
            + (f"LeetCode: {leetcode.get('username')} | solved: {leetcode.get('total_solved')} | rank: {leetcode.get('ranking')}\n" if leetcode else "LeetCode: not found\n")
            + f"Profile match score: {profile_match.get('score', 'N/A')}/100 | level: {profile_match.get('level', 'N/A')}"
        )
        candidate_sections.append(section)

    # Build prior conversation context (all turns except latest user question)
    prior_turns = recent_messages[:-1] if recent_messages and recent_messages[-1].get("role") == "user" else recent_messages
    conversation_context = ""
    if prior_turns:
        conversation_context = "\nPRIOR CONVERSATION:\n" + "\n".join(
            f"{item['role'].upper()}: {item['content'][:1500]}"
            for item in prior_turns
        ) + "\n"

    return (
        f"{role_section}\n\n"
        + "\n\n".join(candidate_sections)
        + conversation_context
        + f"\nQUESTION: {latest_question}\n\n"
        "Answer the question above using the candidate data provided. "
        "Be specific, cite candidate names and evidence fields. "
        "Do not repeat information already covered in the prior conversation."
    )


def _parse_compare_answer(content: str) -> Optional[str]:
    """Accept either plain text or {"answer": string} JSON from any provider."""
    if not content:
        return None
    stripped = content.strip()
    # Try JSON envelope first
    try:
        data = json.loads(stripped)
    except json.JSONDecodeError:
        start = stripped.find("{")
        end = stripped.rfind("}")
        if start != -1 and end != -1 and end > start:
            try:
                data = json.loads(stripped[start : end + 1])
            except json.JSONDecodeError:
                data = None
        else:
            data = None

    if isinstance(data, dict):
        answer = data.get("answer")
        if isinstance(answer, str) and answer.strip():
            return answer.strip()

    # Plain-text response — accept as-is
    return stripped if stripped else None


async def _get_aplayer_compare_reply(
    role: Role,
    candidate_contexts: List[Dict[str, Any]],
    messages: List[Dict[str, str]],
) -> Optional[str]:
    """Send compare prompt to the external APlayer agent."""
    if not APLAYER_USER_ID or not APLAYER_API_KEY:
        return None

    prompt = f"{COMPARE_SYSTEM_PROMPT}\n\n{_build_compare_user_prompt(role, candidate_contexts, messages)}"

    payload = {
        "input": {
            "persistent": False,
            "expyId": "",
            "source": "",
            "conversationId": "",
            "messages": [
                {
                    "role": "user",
                    "payload": {"content": prompt},
                    "context": {"selectedDocuments": [], "hiddenFilters": {}},
                }
            ],
        }
    }

    auth_header = _build_aplayer_auth_header(APLAYER_API_KEY)

    try:
        import httpx

        async with httpx.AsyncClient(timeout=90.0) as client:
            resp = await client.post(
                APLAYER_AGENT_URL,
                json=payload,
                headers={
                    "content-type": "application/json",
                    "x-user-id": APLAYER_USER_ID,
                    "x-authentication": auth_header,
                },
            )
            resp.raise_for_status()
            raw = resp.json()
    except Exception as exc:
        logger.warning("APlayer compare chat failed: %s", exc.__class__.__name__)
        return None

    content = (
        raw.get("output", {}).get("payload", {}).get("content", "")
        or raw.get("output", {}).get("message", {}).get("content", "")
        or raw.get("response", "")
        or raw.get("message", "")
        or raw.get("content", "")
        or ""
    )
    if isinstance(content, list):
        content = " ".join(
            block.get("text", "") if isinstance(block, dict) else str(block)
            for block in content
        )
    return _parse_compare_answer(str(content).strip()) if content else None


async def _get_openai_compare_reply(
    role: Role,
    candidate_contexts: List[Dict[str, Any]],
    messages: List[Dict[str, str]],
) -> Optional[str]:
    if not os.getenv("OPENAI_API_KEY"):
        return None

    try:
        from openai import AsyncOpenAI
    except Exception as exc:
        logger.warning("OpenAI SDK import failed for compare chat: %s", exc.__class__.__name__)
        return None

    try:
        client = AsyncOpenAI()
        response = await client.chat.completions.create(
            model=os.getenv("OPENAI_MODEL", OPENAI_MODEL),
            messages=[
                {"role": "system", "content": COMPARE_SYSTEM_PROMPT},
                {"role": "user", "content": _build_compare_user_prompt(role, candidate_contexts, messages)},
            ],
            temperature=0.3,
            max_tokens=1500,
        )
        content = response.choices[0].message.content or ""
        return _parse_compare_answer(content)
    except Exception as exc:
        logger.warning("OpenAI compare chat failed: %s", exc.__class__.__name__)
        return None


def _bedrock_compare_converse(prompt: str) -> Optional[str]:
    try:
        import boto3
        from botocore.config import Config
    except Exception as exc:
        logger.warning("boto3 import failed for compare chat: %s", exc.__class__.__name__)
        return None

    try:
        config_kwargs = {}
        if os.getenv("AWS_BEARER_TOKEN_BEDROCK"):
            config_kwargs["auth_scheme_preference"] = "bearer"
        client = boto3.client(
            "bedrock-runtime",
            region_name=AWS_REGION,
            config=Config(**config_kwargs) if config_kwargs else None,
        )

        is_inference_profile = BEDROCK_MODEL_ID.startswith("arn:aws:bedrock:")
        if is_inference_profile:
            full_prompt = f"{COMPARE_SYSTEM_PROMPT}\n\n{prompt}"
            converse_kwargs = {
                "modelId": BEDROCK_MODEL_ID,
                "messages": [{"role": "user", "content": [{"text": full_prompt}]}],
                "inferenceConfig": {
                    "temperature": 0.2,
                    "maxTokens": 1000,
                },
            }
        else:
            converse_kwargs = {
                "modelId": BEDROCK_MODEL_ID,
                "system": [{"text": COMPARE_SYSTEM_PROMPT}],
                "messages": [{"role": "user", "content": [{"text": prompt}]}],
                "inferenceConfig": {
                    "temperature": 0.2,
                    "maxTokens": 1000,
                },
            }

        response = client.converse(**converse_kwargs)
        blocks = response.get("output", {}).get("message", {}).get("content", [])
        content = "".join(block.get("text", "") for block in blocks)
        return _parse_compare_answer(content)
    except Exception as exc:
        logger.warning("Bedrock compare chat failed: %s", exc.__class__.__name__)
        return None


async def _get_bedrock_compare_reply(
    role: Role,
    candidate_contexts: List[Dict[str, Any]],
    messages: List[Dict[str, str]],
) -> Optional[str]:
    if not BEDROCK_MODEL_ID:
        return None
    prompt = _build_compare_user_prompt(role, candidate_contexts, messages)
    return await asyncio.to_thread(_bedrock_compare_converse, prompt)


def _deterministic_compare_reply(
    candidate_contexts: List[Dict[str, Any]],
    question: str = "",
) -> str:
    ranked = sorted(
        candidate_contexts,
        key=lambda item: (item.get("analysis") or {}).get("final_score", 0),
        reverse=True,
    )
    if not ranked:
        return "No candidates were provided for comparison."

    lines = ["**Candidate Comparison (offline mode — no LLM provider configured)**\n"]
    for idx, candidate in enumerate(ranked, 1):
        analysis = candidate.get("analysis") or {}
        verification = candidate.get("verification") or {}
        skill_ver = candidate.get("skill_verification") or {}
        name = candidate.get("name", "Unknown")
        score = analysis.get("final_score", "N/A")
        verdict = analysis.get("verdict", "N/A")
        shortlisted = analysis.get("shortlisted", False)
        confidence = verification.get("confidence", "N/A")
        flag_count = verification.get("flag_count", 0)
        skill_score = skill_ver.get("verification_score", "N/A")
        lines.append(
            f"{idx}. **{name}** — Score: {score} | Verdict: {verdict}"
            f" | Shortlisted: {'Yes' if shortlisted else 'No'}"
            f" | Verification: {confidence} ({flag_count} flags)"
            f" | Skills verified: {round(skill_score) if isinstance(skill_score, float) else skill_score}%"
        )
    lines.append("\nTo get deeper conversational analysis, configure OPENAI_API_KEY, APLAYER credentials, or BEDROCK_MODEL_ID.")
    return "\n".join(lines)


async def get_compare_chat_reply(
    role: Role,
    candidate_contexts: List[Dict[str, Any]],
    messages: List[Dict[str, str]],
) -> str:
    # Extract latest question for fallback labelling
    latest_question = ""
    for item in reversed(messages):
        if str(item.get("role", "")).lower() == "user" and item.get("content", "").strip():
            latest_question = item["content"].strip()
            break

    # 1. Always try APlayer first — it is the primary configured LLM in this deployment
    aplayer_answer = await _get_aplayer_compare_reply(role, candidate_contexts, messages)
    if aplayer_answer:
        return aplayer_answer

    # 2. Try configured provider next
    if LLM_PROVIDER == "bedrock":
        bedrock_answer = await _get_bedrock_compare_reply(role, candidate_contexts, messages)
        if bedrock_answer:
            return bedrock_answer
        openai_answer = await _get_openai_compare_reply(role, candidate_contexts, messages)
        if openai_answer:
            return openai_answer
    elif LLM_PROVIDER == "openai":
        openai_answer = await _get_openai_compare_reply(role, candidate_contexts, messages)
        if openai_answer:
            return openai_answer
        bedrock_answer = await _get_bedrock_compare_reply(role, candidate_contexts, messages)
        if bedrock_answer:
            return bedrock_answer
    else:
        openai_answer = await _get_openai_compare_reply(role, candidate_contexts, messages)
        if openai_answer:
            return openai_answer
        bedrock_answer = await _get_bedrock_compare_reply(role, candidate_contexts, messages)
        if bedrock_answer:
            return bedrock_answer

    # 3. Deterministic fallback with question-aware tabular summary
    return _deterministic_compare_reply(candidate_contexts, latest_question)
