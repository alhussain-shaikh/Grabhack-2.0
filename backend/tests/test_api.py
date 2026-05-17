import os
import sys
from pathlib import Path

from fastapi.testclient import TestClient

os.environ.pop("OPENAI_API_KEY", None)
os.environ["LLM_PROVIDER"] = "openai"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.main import app  # noqa: E402


client = TestClient(app)


def test_health_reports_mock_mode():
    response = client.get("/api/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["mock_data"] is True


def test_list_seeded_candidates():
    response = client.get("/api/candidates")
    assert response.status_code == 200
    payload = response.json()
    assert len(payload) >= 6
    assert any(candidate["name"] == "Priya Nair" for candidate in payload)
    assert any(candidate["name"] == "Sofia Wijaya" for candidate in payload)
    assert any(candidate["name"] == "Daniel Koh" for candidate in payload)
    assert any(candidate["name"] == "Nattapong Chai" for candidate in payload)


def test_list_seeded_roles():
    response = client.get("/api/roles")
    assert response.status_code == 200
    payload = response.json()
    assert len(payload) >= 4
    role_ids = {role["id"] for role in payload}
    assert "senior-software-engineer-payments" in role_ids
    assert "product-manager-merchant-onboarding" in role_ids
    assert "data-scientist-credit-collections" in role_ids
    assert "operations-manager-logistics-marketplace" in role_ids


def test_upload_job_description_creates_role():
    jd = b"""Job Title: Senior Backend Engineer, Payments Reliability
Role Level: L5
Team: Grab Financial Group - Payments Platform
Location: Singapore
Experience Required: 6+ years
Tech Stack: Go, Kafka, PostgreSQL, Kubernetes
- Own payment reliability services and settlement workflows.
- Partner with risk, compliance, product, and operations teams.
"""
    response = client.post(
        "/api/roles/upload",
        files={"file": ("jd.txt", jd, "text/plain")},
    )
    assert response.status_code == 200
    role = response.json()["role"]
    assert role["source_type"] == "uploaded"
    assert role["title"] == "Senior Backend Engineer, Payments Reliability"
    assert role["level"] == "L5"
    assert "Go" in role["tech_stack"]
    assert role["criteria"][0]["label"] == "Role and tech-stack depth"


def test_run_analysis_uses_deterministic_fallback_without_openai_key():
    candidate = client.get("/api/candidates").json()[0]
    role = client.get("/api/roles").json()[0]
    response = client.post(
        "/api/analysis/run",
        json={"candidate_id": candidate["id"], "role_id": role["id"]},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "complete"
    assert payload["model_mode"] == "deterministic-fallback"
    assert len(payload["dimensions"]) == 5
    assert len(payload["reasoning_log"]) >= 7


def test_analysis_uses_selected_role_scorecard():
    candidate = client.get("/api/candidates").json()[0]
    roles = client.get("/api/roles").json()
    role = next(item for item in roles if item["id"] == "product-manager-merchant-onboarding")
    response = client.post(
        "/api/analysis/run",
        json={"candidate_id": candidate["id"], "role_id": role["id"]},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["role_id"] == role["id"]
    assert payload["dimensions"][0]["name"] == "Product and domain depth"


def test_workday_application_submission_creates_candidate_and_analysis():
    role = client.get("/api/roles").json()[0]
    resume = b"""Maya Lim
Senior Backend Engineer, Regional Wallet Platform
7 years experience
- Built Go and Kafka wallet services handling 900K events per day.
- Improved settlement reconciliation with risk and operations partners.
Skills: Go, Kafka, PostgreSQL, Kubernetes, gRPC
Education: National University of Singapore
"""
    response = client.post(
        "/api/workday/applications",
        data={
            "role_id": role["id"],
            "candidate_name": "Maya Lim",
            "candidate_email": "maya.lim@example.com",
            "candidate_phone": "+65 8123 4567",
        },
        files={"file": ("resume.txt", resume, "text/plain")},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["application"]["status"] == "auto_analyzed"
    assert payload["application"]["source"] == "mock_workday"
    assert payload["candidate"]["source_type"] == "workday"
    assert payload["candidate"]["name"] == "Maya Lim"
    assert payload["analysis_run"]["candidate_id"] == payload["candidate"]["id"]
    assert payload["analysis_run"]["role_id"] == role["id"]


def test_workday_application_missing_role_returns_404():
    response = client.post(
        "/api/workday/applications",
        data={
            "role_id": "missing-role",
            "candidate_name": "Maya Lim",
            "candidate_email": "maya.lim@example.com",
            "candidate_phone": "+65 8123 4567",
        },
        files={"file": ("resume.txt", b"Maya Lim\nBackend Engineer", "text/plain")},
    )
    assert response.status_code == 404


def test_workday_application_invalid_resume_returns_400():
    role = client.get("/api/roles").json()[0]
    response = client.post(
        "/api/workday/applications",
        data={
            "role_id": role["id"],
            "candidate_name": "Maya Lim",
            "candidate_email": "maya.lim@example.com",
            "candidate_phone": "+65 8123 4567",
        },
        files={"file": ("resume.exe", b"not a resume", "application/octet-stream")},
    )
    assert response.status_code == 400


def test_workday_application_invalid_email_returns_400():
    role = client.get("/api/roles").json()[0]
    response = client.post(
        "/api/workday/applications",
        data={
            "role_id": role["id"],
            "candidate_name": "Maya Lim",
            "candidate_email": "not-an-email",
            "candidate_phone": "+65 8123 4567",
        },
        files={"file": ("resume.txt", b"Maya Lim\nBackend Engineer", "text/plain")},
    )
    assert response.status_code == 400


def test_workday_application_listing_returns_applications():
    response = client.get("/api/workday/applications")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_close_role_purges_workday_applicants_and_blocks_new_application():
    role = client.get("/api/roles").json()[0]
    resume = b"""Maya Lim
Senior Backend Engineer, Regional Wallet Platform
7 years experience
- Built Go and Kafka wallet services handling 900K events per day.
"""

    submission = client.post(
        "/api/workday/applications",
        data={
            "role_id": role["id"],
            "candidate_name": "Maya Lim",
            "candidate_email": "maya.lim@example.com",
            "candidate_phone": "+65 8123 4567",
        },
        files={"file": ("resume.txt", resume, "text/plain")},
    )
    assert submission.status_code == 200
    created_candidate_id = submission.json()["candidate"]["id"]

    close_response = client.post(f"/api/roles/{role['id']}/close")
    assert close_response.status_code == 200
    close_payload = close_response.json()
    assert close_payload["role"]["is_open"] is False
    assert close_payload["applications_removed"] >= 1
    assert close_payload["candidates_removed"] >= 1

    blocked_submission = client.post(
        "/api/workday/applications",
        data={
            "role_id": role["id"],
            "candidate_name": "Rina Ho",
            "candidate_email": "rina.ho@example.com",
            "candidate_phone": "+65 8111 1111",
        },
        files={"file": ("resume.txt", b"Rina Ho\nBackend Engineer", "text/plain")},
    )
    assert blocked_submission.status_code == 409

    deleted_candidate = client.get(f"/api/candidates/{created_candidate_id}")
    assert deleted_candidate.status_code == 404


def test_close_role_blocks_analysis_for_closed_role():
    role = client.get("/api/roles").json()[1]
    candidate = client.get("/api/candidates").json()[0]

    close_response = client.post(f"/api/roles/{role['id']}/close")
    assert close_response.status_code == 200

    analysis_response = client.post(
        "/api/analysis/run",
        json={"candidate_id": candidate["id"], "role_id": role["id"]},
    )
    assert analysis_response.status_code == 409


def test_missing_candidate_returns_404():
    role = client.get("/api/roles").json()[0]
    response = client.post(
        "/api/analysis/run",
        json={"candidate_id": "missing", "role_id": role["id"]},
    )
    assert response.status_code == 404
