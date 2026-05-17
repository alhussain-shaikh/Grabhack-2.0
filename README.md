# A-Player Identification Agent

Full-stack hackathon prototype for a Grab-style A-Player Identification Tool. The app turns high-volume candidate vetting into an auditable agent workflow with mock data, local state, vector-memory retrieval, and optional OpenAI reasoning.

## Problem

At super-app scale, recruiters cannot manually apply nuanced role criteria, historical success patterns, and hiring principles to every candidate without burnout or inconsistency. Generic automation can filter keywords, but it usually cannot explain tradeoffs or identify high-potential profiles early.

This prototype helps recruiters focus on strategic sourcing by producing:

- A weighted candidate score against the selected target role.
- Evidence-backed reasoning logs.
- Similar mock historical success patterns.
- Risks and next interview probes.
- A clear guardrail that this is a recruiter aid, not an automated hiring decision.

## Agent Toolkit

- Frontend: React, Vite, TypeScript, Tailwind, Mermaid, lucide-react.
- Backend: FastAPI, Pydantic, SQLite, pypdf.
- Agent: LangGraph-style staged workflow implemented in Python.
- Memory: Chroma local vector store when installed, with deterministic in-memory fallback.
- LLM: Amazon Bedrock or OpenAI server-side adapter, with deterministic fallback when no provider is configured.
- Fallback: deterministic scoring and rationale generation when no model key is configured.

## Architecture

The backend exposes `/api/architecture`, and the frontend renders it as a Mermaid diagram.

Core flow:

1. React recruiter workspace selects a seeded role or uploads a custom job description.
2. Candidate applies through the mock Workday apply page.
3. FastAPI stores the application event, parses the resume, and creates the candidate.
4. The agent retrieves mock historical high-performer patterns from Chroma.
5. The agent scores five weighted dimensions.
6. OpenAI produces structured recruiter rationale when configured.
7. The guardrail layer rejects unsupported or absolute hiring claims.
8. SQLite stores the application, candidate, analysis run, and reasoning log.
9. The frontend displays the verdict, evidence, risks, and next steps.

## Setup

### Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

The backend works without an LLM key by using deterministic fallback reasoning. To use Amazon Bedrock:

```bash
export LLM_PROVIDER="bedrock"
export AWS_REGION="us-east-1"
export BEDROCK_MODEL_ID="anthropic.claude-3-5-sonnet-20241022-v2:0"
export AWS_BEARER_TOKEN_BEDROCK="your-bedrock-api-key"
export AWS_AUTH_SCHEME_PREFERENCE="bearer"
uvicorn app.main:app --reload --port 8000
```

You can use `AWS_BEARER_TOKEN_BEDROCK` for a Bedrock API key/bearer token. If you see `NoCredentialsError`, set `AWS_AUTH_SCHEME_PREFERENCE=bearer` so Botocore does not choose SigV4. You can also use the normal AWS credential chain: `AWS_PROFILE`, SSO, environment keys, or an attached role with `bedrock:InvokeModel`.

To use OpenAI instead:

```bash
export LLM_PROVIDER="openai"
export OPENAI_API_KEY="your-key"
export OPENAI_MODEL="gpt-4o-mini"
uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

## Demo Flow

1. Start the FastAPI backend.
2. Start the Vite frontend.
3. Use the role selector to switch between:
   - Senior Software Engineer, Payments
   - Product Manager, Merchant Onboarding
   - Data Scientist, Credit Collections
   - Operations Manager, Logistics Marketplace
4. Select Priya Nair to show a clear A-Player case for payments engineering.
5. Select Sofia Wijaya, Daniel Koh, or Nattapong Chai to show stronger fits for merchant, collections, and logistics roles.
6. Select Marcus Tan or Arjun Mehta to show more role-dependent tradeoffs.
7. Upload `backend/data/sample_job_description.txt` to create a custom role from a JD.
8. Open the `Mock Workday` tab.
9. Select the uploaded role, fill candidate details, and upload `backend/data/sample_resume.txt`.
10. Submit the application to auto-create the candidate and run analysis.
11. Return to Dashboard and open the new Workday candidate.
12. Inspect the reasoning log, score breakdown, retrieved patterns, guardrails, and next steps.
13. Copy or export the analysis JSON for auditability.

## API Surface

- `GET /api/health`
- `GET /api/roles`
- `POST /api/roles/upload`
- `GET /api/candidates`
- `GET /api/candidates/{candidate_id}`
- `POST /api/candidates/upload`
- `GET /api/workday/applications`
- `POST /api/workday/applications`
- `POST /api/analysis/run`
- `GET /api/analysis/{run_id}`
- `GET /api/architecture`

## Assumptions and Guardrails

- All candidate and historical-success data is mock data.
- No access to live Grab production data or APIs is required.
- API keys and AWS credentials never go to the browser.
- LLM output must be structured JSON.
- Claims must be grounded in parsed resume data, role criteria, or mock historical patterns.
- The agent recommends recruiter actions only.
- Every analysis run is stored in SQLite for auditability.
- Chroma is used locally when available; the fallback keeps the demo self-contained.
- The seeded role catalog can be extended in `backend/app/seed_data.py`; each role should use criteria ids already understood by the scorer: `technical`, `impact`, `trajectory`, `collaboration`, and `culture`.

## Tests

```bash
cd backend
source .venv/bin/activate
PYTHONPATH=. pytest
```

The tests cover health, seeded candidates, deterministic fallback analysis, and missing-candidate errors.

## Future Production Path

- Replace mock historical patterns with approved, privacy-safe internal benchmarks.
- Add human-review feedback to tune weights and retrieval.
- Integrate with ATS and interview scheduling systems through scoped service accounts.
- Add structured bias checks, adverse-impact monitoring, and recruiter override tracking.
- Use a job queue for long-running analyses and real-time streaming logs.
- Add authentication, authorization, and environment-specific audit retention.
