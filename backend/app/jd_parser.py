import re
import uuid
from typing import List

from .models import Criterion, Role
from .seed_data import GRAB_PRINCIPLES


TECH_KEYWORDS = [
    "Go",
    "Python",
    "Java",
    "JavaScript",
    "TypeScript",
    "React",
    "Node.js",
    "FastAPI",
    "Kafka",
    "Spark",
    "Airflow",
    "Cassandra",
    "PostgreSQL",
    "MySQL",
    "Redis",
    "Kubernetes",
    "Docker",
    "gRPC",
    "Spring Boot",
    "SQL",
    "XGBoost",
    "TensorFlow",
    "PyTorch",
    "Experimentation",
    "A/B testing",
    "Product strategy",
]


def _slug(text: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "-", text.lower()).strip("-")
    return cleaned[:56] or f"uploaded-role-{uuid.uuid4().hex[:8]}"


def _lines(text: str) -> List[str]:
    return [line.strip(" -*•\t") for line in text.splitlines() if line.strip(" -*•\t")]


def _field(lines: List[str], labels: List[str], fallback: str) -> str:
    for line in lines:
        for label in labels:
            pattern = rf"^{re.escape(label)}\s*[:\-]\s*(.+)$"
            match = re.search(pattern, line, re.I)
            if match:
                return match.group(1).strip()
    return fallback


def _title(lines: List[str], filename: str) -> str:
    explicit = _field(lines, ["Job Title", "Role", "Position", "Title"], "")
    if explicit:
        return explicit
    for line in lines[:8]:
        if len(line) <= 90 and not re.search(r"(about|responsibilities|requirements|skills)", line, re.I):
            return re.sub(r"^(job description|opening)\s*[:\-]\s*", "", line, flags=re.I).strip()
    return filename.rsplit(".", 1)[0].replace("_", " ").replace("-", " ").title()


def _level(lines: List[str], text: str) -> str:
    explicit = _field(lines, ["Level", "Role Level", "Seniority"], "")
    if explicit:
        return explicit
    match = re.search(r"\b(L[3-8]|IC[3-8]|senior|staff|lead|principal|manager)\b", text, re.I)
    return match.group(1).upper() if match else "Not specified"


def _experience(text: str) -> str:
    match = re.search(
        r"(\d+(?:\.\d+)?\+?\s*(?:-|to)?\s*\d*\+?\s*(?:years|yrs|year|yr)[^.:\n]*(?:experience|exp)?)",
        text,
        re.I,
    )
    if match:
        return match.group(1).strip()
    return "Not specified"


def _tech_stack(text: str) -> List[str]:
    found = []
    lower = text.lower()
    for skill in TECH_KEYWORDS:
        if skill.lower() in lower and skill not in found:
            found.append(skill)
    explicit = re.search(r"(?:tech stack|technology stack|skills|required skills)\s*[:\-]\s*(.+)", text, re.I)
    if explicit:
        for item in re.split(r"[,/|;]", explicit.group(1)):
            cleaned = item.strip(" .")
            if 2 <= len(cleaned) <= 40 and cleaned not in found:
                found.append(cleaned)
    return found[:14]


def _responsibilities(lines: List[str]) -> List[str]:
    signals = []
    metadata_labels = (
        "job title",
        "role level",
        "level",
        "team",
        "department",
        "location",
        "market",
        "experience required",
        "tech stack",
        "technology stack",
        "skills",
        "required skills",
    )
    verbs = [
        "build",
        "lead",
        "own",
        "design",
        "manage",
        "partner",
        "drive",
        "improve",
        "develop",
        "define",
        "launch",
        "analyze",
        "collaborate",
    ]
    for line in lines:
        lower = line.lower()
        if any(lower.startswith(f"{label}:") or lower.startswith(f"{label} -") for label in metadata_labels):
            continue
        if any(lower.startswith(verb) or f" {verb}" in lower for verb in verbs):
            signals.append(line)
    return signals[:8]


def parse_job_description_text(text: str, filename: str) -> Role:
    lines = _lines(text)
    title = _title(lines, filename)
    department = _field(lines, ["Team", "Department", "Org", "Function"], "Uploaded team")
    location = _field(lines, ["Location", "Market"], "Not specified")
    level = _level(lines, text)
    experience_required = _experience(text)
    tech_stack = _tech_stack(text)
    responsibilities = _responsibilities(lines)
    tech_desc = ", ".join(tech_stack) if tech_stack else "role-specific tools and domain knowledge"
    responsibility_desc = "; ".join(responsibilities[:2]) if responsibilities else "core ownership described in the uploaded JD"

    return Role(
        id=f"uploaded-{_slug(title)}-{uuid.uuid4().hex[:6]}",
        title=title,
        level=level,
        department=department,
        location=location,
        criteria=[
            Criterion(
                id="technical",
                label="Role and tech-stack depth",
                description=f"Required stack/domain: {tech_desc}",
                weight=30,
            ),
            Criterion(
                id="impact",
                label="Impact and ownership",
                description=f"Expected ownership: {responsibility_desc}",
                weight=25,
            ),
            Criterion(
                id="trajectory",
                label="Experience and level fit",
                description=f"Target level {level}; experience required: {experience_required}",
                weight=20,
            ),
            Criterion(
                id="collaboration",
                label="Team collaboration fit",
                description=f"Team/function: {department}; cross-functional execution expected",
                weight=15,
            ),
            Criterion(
                id="culture",
                label="Grab principles fit",
                description="Heart, hunger, honour, humility, and evidence-grounded decisions",
                weight=10,
            ),
        ],
        grab_principles=GRAB_PRINCIPLES,
        experience_required=experience_required,
        tech_stack=tech_stack,
        responsibilities=responsibilities,
        source_type="uploaded",
        job_description_text=text[:12000],
    )
