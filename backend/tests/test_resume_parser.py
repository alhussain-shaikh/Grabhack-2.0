import sys
from pathlib import Path

import pytest
from fastapi import HTTPException

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import resume_parser  # noqa: E402
from app.resume_parser import parse_resume_text  # noqa: E402


def test_parse_resume_text_handles_sectioned_resume():
    text = """PRIYA NAIR
Email: priya.nair@example.com
Senior Backend Engineer, Payments Platform

Technical Skills: Go | Kafka | PostgreSQL | Kubernetes | gRPC

Professional Experience
- Led migration of settlement services to event-driven architecture,
  reducing reconciliation failures by 35%.
- Built payment APIs supporting 2M transactions per day.

Education
National University of Singapore
"""

    candidate = parse_resume_text(text, "priya_resume.pdf")

    assert candidate.name == "Priya Nair"
    assert "Senior Backend Engineer" in candidate.current_role
    assert "Go" in candidate.skills
    assert "Kafka" in candidate.skills
    assert any("reducing reconciliation failures" in item for item in candidate.experience)
    assert "National University of Singapore" in candidate.education


def test_parse_resume_text_handles_multiline_skills_block():
    text = """Arjun Mehta
Product Manager
arjun@example.com

Skills
Python
SQL
Experimentation
Stakeholder Management

Experience
Developed onboarding experiments that improved conversion by 22%.
Managed cross-functional rollout across 4 markets.
"""

    candidate = parse_resume_text(text, "arjun_resume.pdf")

    assert candidate.name == "Arjun Mehta"
    assert candidate.current_role == "Product Manager"
    assert "Python" in candidate.skills
    assert "SQL" in candidate.skills
    assert any("improved conversion by 22%" in item for item in candidate.experience)


def test_pdf_text_extraction_uses_ocr_fallback_when_primary_text_is_low(monkeypatch):
    monkeypatch.setattr(resume_parser, "_extract_pdf_text_with_pypdf", lambda _: "scant")
    monkeypatch.setattr(
        resume_parser,
        "_extract_pdf_text_with_ocr",
        lambda _: "Maya Lim\nSenior Backend Engineer\nBuilt payment APIs handling 2M transactions.",
    )
    monkeypatch.delenv("APLAYER_OCR_FALLBACK_ENABLED", raising=False)

    text = resume_parser._extract_pdf_text(b"dummy", "resume")
    assert "Senior Backend Engineer" in text


def test_pdf_text_extraction_fails_when_ocr_disabled_and_low_text(monkeypatch):
    monkeypatch.setattr(resume_parser, "_extract_pdf_text_with_pypdf", lambda _: "tiny")
    monkeypatch.setenv("APLAYER_OCR_FALLBACK_ENABLED", "false")

    with pytest.raises(HTTPException) as error:
        resume_parser._extract_pdf_text(b"dummy", "resume")

    assert error.value.status_code == 400
    assert "OCR fallback is disabled" in str(error.value.detail)


def test_parse_resume_text_handles_contact_suffix_name_and_company_role_header():
    text = """AL-HUSSAIN HAKIM SHAIKH phone+91-8850454091
B.Tech in Computer Engineering /envelope alhussainshaikh345@gmail.com

Education
- Vishwakarma Institute of Technology, Pune 2021 - 2025

Experience
- Wolters Kluwer | Associate Product Software Engineer [Jul 2024 - Present]
- Engineered Java-based microservices and RESTful APIs, reducing response time by 20%.
"""

    candidate = parse_resume_text(text, "RESUME_AL_HUSSAIN_UPDATE.pdf")

    assert candidate.name == "Al-Hussain Hakim Shaikh"
    assert candidate.current_role == "Associate Product Software Engineer"
    assert candidate.years_experience >= 2
