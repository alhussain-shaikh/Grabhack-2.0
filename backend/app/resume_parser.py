import io
import os
import re
import uuid
from datetime import datetime
from typing import Dict, List

from fastapi import HTTPException, UploadFile

from .models import Candidate, Link


SKILL_KEYWORDS = [
    "Go",
    "Python",
    "Java",
    "Kafka",
    "Cassandra",
    "PostgreSQL",
    "MySQL",
    "Redis",
    "Kubernetes",
    "Docker",
    "gRPC",
    "Spring Boot",
    "Selenium",
    "PCI-DSS",
    "REST APIs",
    "LangChain",
    "FastAPI",
    "React",
]

ACTION_VERBS = [
    "led",
    "built",
    "designed",
    "implemented",
    "owned",
    "launched",
    "improved",
    "reduced",
    "managed",
    "developed",
    "migrated",
    "mentored",
    "optimized",
    "automated",
]

ROLE_HINTS = [
    "engineer",
    "manager",
    "scientist",
    "analyst",
    "architect",
    "consultant",
    "developer",
    "lead",
    "director",
    "product",
    "operations",
]

SECTION_ALIASES = {
    "skills": {
        "skills",
        "technical skills",
        "core skills",
        "core competencies",
        "tech stack",
        "technologies",
    },
    "experience": {
        "experience",
        "work experience",
        "professional experience",
        "employment",
        "employment history",
    },
    "education": {
        "education",
        "academic background",
        "academics",
        "qualifications",
    },
}

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MIN_ALPHA_CHARS = 40


def _normalize_text(text: str) -> str:
    normalized = text.replace("\x00", " ").replace("\r", "\n")
    normalized = normalized.replace("\u2022", "\n- ")
    normalized = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", normalized)
    normalized = re.sub(r"[ \t]+", " ", normalized)
    normalized = re.sub(r"\n{3,}", "\n\n", normalized)
    return normalized.strip()


def _is_low_text_content(text: str) -> bool:
    return len(re.findall(r"[A-Za-z]", text)) < MIN_ALPHA_CHARS


def _extract_pdf_text_with_pypdf(body: bytes) -> str:
    try:
        from pypdf import PdfReader
    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail=(
                "PDF parsing requires pypdf. Install backend requirements first. "
                f"Missing dependency: {exc.__class__.__name__}"
            ),
        )

    try:
        reader = PdfReader(io.BytesIO(body))
        page_texts = []
        for page in reader.pages:
            candidates = []
            try:
                extracted = page.extract_text() or ""
                if extracted.strip():
                    candidates.append(extracted)
            except Exception:
                pass
            try:
                extracted_layout = page.extract_text(extraction_mode="layout") or ""
                if extracted_layout.strip():
                    candidates.append(extracted_layout)
            except Exception:
                pass
            if candidates:
                page_texts.append(max(candidates, key=lambda value: len(value.strip())))
        return _normalize_text("\n".join(page_texts))
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not parse PDF: {exc}")


def _extract_pdf_text_with_ocr(body: bytes) -> str:
    try:
        import pypdfium2 as pdfium
        import pytesseract
    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail=(
                "This PDF appears to be image-based. Enable OCR by installing optional "
                "dependencies: pypdfium2, pytesseract, Pillow, and Tesseract system binary. "
                f"Missing dependency: {exc.__class__.__name__}"
            ),
        )

    try:
        pages_text: List[str] = []
        document = pdfium.PdfDocument(body)
        for index in range(len(document)):
            page = document[index]
            bitmap = page.render(scale=2)
            image = bitmap.to_pil()
            extracted = pytesseract.image_to_string(image)
            if extracted and extracted.strip():
                pages_text.append(extracted)
            page.close()
            bitmap.close()
        document.close()
        return _normalize_text("\n".join(pages_text))
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not OCR PDF: {exc}")


def _extract_pdf_text(body: bytes, artifact_name: str) -> str:
    text = _extract_pdf_text_with_pypdf(body)
    if text.strip() and not _is_low_text_content(text):
        return text

    ocr_enabled = os.getenv("APLAYER_OCR_FALLBACK_ENABLED", "true").strip().lower() != "false"
    if not ocr_enabled:
        raise HTTPException(
            status_code=400,
            detail=(
                f"No readable text found in PDF {artifact_name}. "
                "OCR fallback is disabled by APLAYER_OCR_FALLBACK_ENABLED=false."
            ),
        )

    ocr_text = _extract_pdf_text_with_ocr(body)
    if not ocr_text.strip() or _is_low_text_content(ocr_text):
        raise HTTPException(
            status_code=400,
            detail=(
                "No readable text found in PDF after OCR. "
                "Upload a text-readable PDF, .txt, or .md resume."
            ),
        )
    return ocr_text


def _clean_line(line: str) -> str:
    return re.sub(r"\s+", " ", line).strip()


def _heading_key(line: str) -> str:
    value = line.strip().lower().rstrip(":")
    value = re.sub(r"[^a-z/& ]", "", value)
    return re.sub(r"\s+", " ", value).strip()


def _canonical_section(line: str) -> str:
    key = _heading_key(line)
    for section, aliases in SECTION_ALIASES.items():
        if key in aliases:
            return section
    return ""


def _is_section_header(line: str) -> bool:
    return bool(_canonical_section(line))


def _is_contact_line(line: str) -> bool:
    lower = line.lower()
    return (
        "@" in line
        or "linkedin" in lower
        or "github" in lower
        or "http" in lower
        or bool(re.search(r"\+?\d[\d\s\-()]{7,}", line))
    )


def _strip_contact_suffix(line: str) -> str:
    lower = line.lower()
    cut_tokens = [
        " phone",
        "phone",
        " email",
        "email",
        " linkedin",
        " github",
        " http",
        " www.",
        " /",
    ]
    positions = [lower.find(token) for token in cut_tokens if lower.find(token) > 0]
    if positions:
        line = line[: min(positions)]
    line = re.sub(r"\S+@\S+", "", line)
    line = re.sub(r"\+?\d[\d\s\-()]{7,}", "", line)
    return _clean_line(line)


def _merge_wrapped_lines(lines: List[str]) -> List[str]:
    merged: List[str] = []
    for raw in lines:
        line = _clean_line(raw)
        if not line:
            continue
        if (
            merged
            and not _is_section_header(line)
            and not _is_contact_line(line)
            and not line.startswith(("-", "*", "•"))
            and line[:1].islower()
        ):
            merged[-1] = f"{merged[-1]} {line}"
            continue
        merged.append(line)
    return merged


def _split_sections(lines: List[str]) -> Dict[str, List[str]]:
    sections: Dict[str, List[str]] = {"root": []}
    current = "root"

    for line in lines:
        with_inline = re.match(r"^([A-Za-z/& ]{2,40}):\s*(.+)$", line)
        if with_inline:
            section = _canonical_section(with_inline.group(1))
            if section:
                current = section
                sections.setdefault(current, []).append(_clean_line(with_inline.group(2)))
                continue

        section = _canonical_section(line)
        if section:
            current = section
            sections.setdefault(current, [])
            continue

        sections.setdefault(current, []).append(line)
    return sections


async def extract_upload_text(file: UploadFile, artifact_name: str = "file") -> str:
    filename = file.filename or "resume.txt"
    body = await file.read()
    if not body:
        raise HTTPException(status_code=400, detail=f"Uploaded {artifact_name} is empty.")
    if len(body) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=400,
            detail=f"Uploaded {artifact_name} is too large. Maximum supported size is 5MB.",
        )

    if filename.lower().endswith(".pdf"):
        return _extract_pdf_text(body, artifact_name)

    if not (filename.lower().endswith(".txt") or filename.lower().endswith(".md")):
        raise HTTPException(status_code=400, detail=f"Upload a .txt, .md, or .pdf {artifact_name}.")

    try:
        return body.decode("utf-8")
    except UnicodeDecodeError:
        return body.decode("latin-1")


def _extract_name(lines: List[str], filename: str) -> str:
    for line in lines[:8]:
        if _is_section_header(line):
            continue
        candidate_line = _strip_contact_suffix(line)
        if not candidate_line:
            continue
        cleaned = re.sub(r"[^A-Za-z .'-]", "", candidate_line).strip()
        words = [word for word in cleaned.split() if word]
        if 2 <= len(words) <= 6 and 4 <= len(cleaned) <= 80:
            if cleaned.isupper():
                return cleaned.title()
            if any(char.islower() for char in cleaned) and any(char.isupper() for char in cleaned):
                return cleaned
    return filename.rsplit(".", 1)[0].replace("_", " ").replace("-", " ").title()


def _extract_years(text: str, sections: Dict[str, List[str]]) -> float:
    matches = re.findall(r"(\d+(?:\.\d+)?)\+?\s*(?:years|yrs|year|yr)", text, re.I)
    if matches:
        values = [float(value) for value in matches if float(value) <= 50]
        if values:
            return max(values)

    current_year = datetime.utcnow().year
    source = "\n".join(sections.get("experience", [])) or text
    date_ranges = re.findall(r"(20\d{2})\s*[-–]\s*(present|20\d{2})", source, re.I)
    if date_ranges:
        starts = []
        for start, end in date_ranges:
            start_year = int(start)
            if start_year > current_year:
                continue
            starts.append(start_year)
        if starts:
            estimate = max(0.0, float(current_year - min(starts) + 1))
            return min(estimate, 40.0)

    years = [
        int(value)
        for value in re.findall(r"\b(20\d{2})\b", source)
        if 1990 <= int(value) <= current_year
    ]
    if years:
        estimate = max(0.0, float(current_year - min(years) + 1))
        return min(estimate, 40.0)
    return 0.0


def _extract_skills(text: str, sections: Dict[str, List[str]]) -> List[str]:
    found = []
    seen = set()

    for line in sections.get("skills", []):
        for token in re.split(r"[,|/•]", line):
            cleaned = token.strip().strip(".-")
            if len(cleaned) < 2 or len(cleaned) > 30:
                continue
            lower = cleaned.lower()
            if lower in seen:
                continue
            seen.add(lower)
            found.append(cleaned)

    lower = text.lower()
    for skill in SKILL_KEYWORDS:
        key = skill.lower()
        if key in lower and key not in seen:
            seen.add(key)
            found.append(skill)
    return found[:12] or ["Structured resume review required"]


def _extract_education(lines: List[str], sections: Dict[str, List[str]]) -> str:
    for line in sections.get("education", []):
        if line:
            return line

    education_markers = [
        "university",
        "college",
        "institute",
        "b.tech",
        "b.sc",
        "b.e.",
        "m.tech",
        "masters",
        "degree",
        "iit",
        "nus",
    ]
    for line in lines:
        lower = line.lower()
        if any(marker in lower for marker in education_markers):
            return line
    return "Not specified in uploaded resume"


def _extract_experience(lines: List[str], sections: Dict[str, List[str]]) -> List[str]:
    source = sections.get("experience") or lines
    bullets = []
    for line in source:
        cleaned = line.lstrip("-*• ").strip()
        if not cleaned:
            continue
        if _is_section_header(cleaned) or _is_contact_line(cleaned):
            continue
        lower = cleaned.lower()
        if any(
            verb in lower for verb in ACTION_VERBS
        ):
            bullets.append(cleaned)
            continue
        if re.search(r"\b\d+(?:\.\d+)?\s*(?:%|k|m|b|x|users|transactions|projects)\b", lower):
            bullets.append(cleaned)

    fallback = [line for line in source if line and not _is_contact_line(line)]
    return bullets[:8] or fallback[:4] or ["Resume uploaded; agent needs recruiter review."]


def _extract_current_role(lines: List[str], name: str) -> str:
    for line in lines:
        lower = line.lower()
        if _is_section_header(line):
            continue
        if "|" in line and "experience" not in lower:
            parts = [part.strip(" -") for part in line.split("|") if part.strip()]
            if len(parts) >= 2:
                role = re.sub(r"\[[^\]]+\]", "", parts[1]).strip(" -")
                role = _clean_line(role)
                if role and any(marker in role.lower() for marker in ROLE_HINTS):
                    return role

    for line in lines[:12]:
        lower = line.lower()
        if line == name or _is_contact_line(line) or _is_section_header(line):
            continue
        if any(marker in lower for marker in ["cgpa", "university", "college", "degree", "education"]):
            continue
        if any(marker in lower for marker in ROLE_HINTS):
            return line
    return lines[1] if len(lines) > 1 else "Uploaded candidate"


def _extract_links(text: str) -> List[Link]:
    """Extract LinkedIn, GitHub, portfolio, LeetCode, and other relevant links from resume."""
    links: List[Link] = []
    lower_text = text.lower()

    # LinkedIn
    linkedin_match = re.search(r'https?://(?:www\.)?linkedin\.com/in/[\w-]+', lower_text)
    if linkedin_match:
        links.append(Link(name="LinkedIn", url=linkedin_match.group(0)))
    elif "linkedin" in lower_text and ("/in/" in lower_text or "linkedin.com" in lower_text):
        # Fallback if URL is malformed
        links.append(Link(name="LinkedIn", url="https://linkedin.com"))

    # GitHub
    github_match = re.search(r'https?://(?:www\.)?github\.com/[\w-]+', lower_text)
    if github_match:
        links.append(Link(name="GitHub", url=github_match.group(0)))
    elif "github" in lower_text and "github.com" in lower_text:
        links.append(Link(name="GitHub", url="https://github.com"))

    # LeetCode
    leetcode_match = re.search(r'https?://(?:www\.)?leetcode\.com/[\w-]+', lower_text)
    if leetcode_match:
        links.append(Link(name="LeetCode", url=leetcode_match.group(0)))

    # Portfolio/Website (generic https/http links)
    url_matches = re.findall(r'https?://[^\s<>"{}|\\^`\[\]]*[^\s<>"{}|\\^`\[\].,;!?()]', text)
    for url in url_matches:
        # Skip if already captured as LinkedIn/GitHub/LeetCode
        if any(domain in url.lower() for domain in ["linkedin.com", "github.com", "leetcode.com"]):
            continue
        # Add portfolio/website links
        if len(links) < 5:  # Limit to 5 links
            domain = re.search(r'https?://(?:www\.)?([^/]+)', url)
            if domain:
                domain_name = domain.group(1).replace("www.", "").split(".")[0].title()
                links.append(Link(name=f"{domain_name} Portfolio", url=url))

    return links[:5]  # Return max 5 links


def parse_resume_text(text: str, filename: str) -> Candidate:
    normalized = _normalize_text(text)
    raw_lines = [line.strip() for line in normalized.splitlines() if line.strip()]
    lines = _merge_wrapped_lines(raw_lines)
    sections = _split_sections(lines)
    name = _extract_name(lines, filename)
    current_role = _extract_current_role(lines, name)
    skills = _extract_skills(normalized, sections)
    links = _extract_links(text)
    return Candidate(
        id=f"upload-{uuid.uuid4().hex[:10]}",
        name=name,
        current_role=current_role,
        years_experience=_extract_years(normalized, sections),
        skills=skills,
        experience=_extract_experience(lines, sections),
        education=_extract_education(lines, sections),
        source_type="uploaded",
        tags=skills[:3],
        links=links,
        resume_text=normalized[:12000],
    )
