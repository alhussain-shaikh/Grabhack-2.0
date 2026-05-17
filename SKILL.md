# Agentic Hiring System Skills

## Overview

This document describes the custom agent skills and workflows for the **Agentic Hiring System**—an LLM-driven platform that uses explainable AI to parse resumes, score candidates, and generate hiring recommendations.

**System Purpose**: Enable HR teams to shortlist top candidates with full visibility into scoring logic, reasoning, and decision transparency.

---

## Core Workflows

### 1. Resume Parsing & Candidate Profiling

**Workflow**: Upload resume → LLM-guided extraction → Structured candidate profile

**What the agent does:**
- Extracts candidate information: name, title, years of experience, contact details
- Parses work experience: company, role, duration, key achievements
- Identifies projects: personal projects, portfolio work, notable accomplishments
- Extracts technical & domain skills with proficiency levels
- Parses education: degrees, institution, graduation year, GPA
- Captures social links: GitHub, LeetCode, LinkedIn, portfolio URLs

**Entry Point:** `POST /api/candidates/upload-resume`

**Example Input:**
```
Senior Backend Engineer with 8 years experience building payment systems.
Built real-time fraud detection handling 50M+ transactions daily.
Languages: Go, Python, Java. Stack: PostgreSQL, Kafka, Kubernetes.
```

**Example Output:**
```json
{
  "name": "Ethan Tan",
  "title": "Senior Backend Engineer",
  "years": 8,
  "experience": [
    {
      "company": "Stripe",
      "role": "Senior Backend Engineer",
      "duration": "2021-Present",
      "achievements": ["Led fraud detection system", "Architected payment routing"]
    }
  ],
  "projects": [
    {
      "name": "Real-time Fraud Detection",
      "description": "ML-based system reducing fraud by 35%",
      "tech_used": ["Python", "TensorFlow", "PostgreSQL"],
      "url": "github.com/..."
    }
  ],
  "skills": ["Go", "Python", "PostgreSQL", "Kafka"],
  "links": {
    "github": "github.com/ethantandev",
    "leetcode": "leetcode.com/ethantandev",
    "linkedin": "linkedin.com/in/ethantandev"
  }
}
```

---

### 2. Job Description Analysis & Skill Extraction

**Workflow**: Upload JD → Agent-based parsing → Extract requirements & scoring criteria

**What the agent does:**
- Parses job title, department, seniority level
- Extracts required technical skills with proficiency levels
- Identifies domain expertise requirements (e.g., "payments domain", "ML/AI")
- Captures soft skills: communication, leadership, collaboration
- Determines years of experience required
- Identifies "nice-to-have" vs "must-have" criteria
- Infers scoring weights for criteria (experience: 30%, technical: 40%, culture: 20%, etc.)

**Entry Point:** `POST /api/roles/upload` (agent-based JD parsing in progress)

**Example Input:**
```
Senior Payment Systems Engineer

Responsible for:
- Design scalable payment processing systems handling 1M+ TPS
- Lead team of 5+ engineers, mentor junior developers
- Work with distributed systems, event streaming, databases

Required:
- 5+ years backend engineering
- Strong Go/Java/Python experience
- PostgreSQL, Kafka expertise
- Experience with payment or fintech systems

Nice to have:
- ML for fraud detection
- AWS/Kubernetes experience
- Open source contributions
```

**Example Output:**
```json
{
  "role_title": "Senior Payment Systems Engineer",
  "seniority": "senior",
  "years_required": 5,
  "criteria": [
    {
      "dimension": "technical",
      "weight": 0.40,
      "required_skills": ["Go", "Java", "Python", "PostgreSQL", "Kafka"],
      "proficiency": "expert"
    },
    {
      "dimension": "domain",
      "weight": 0.25,
      "requirement": "Payment systems / fintech experience",
      "minimum_years": 2
    },
    {
      "dimension": "leadership",
      "weight": 0.20,
      "requirement": "Team leadership experience",
      "minimum_years": 3
    },
    {
      "dimension": "culture",
      "weight": 0.15,
      "traits": ["collaboration", "communication", "initiative"]
    }
  ]
}
```

---

### 3. Candidate Scoring & Reasoning

**Workflow:** Candidate profile + Job criteria → Multi-dimensional scoring → Explainable reasoning

**Scoring Methodology:**

The agent evaluates candidates across **5 weighted dimensions**:

1. **Technical Skills** (30-40%)
   - Tech stack alignment (e.g., Go, Python, PostgreSQL match)
   - Language proficiency (expert vs intermediate vs beginner)
   - Domain-specific technical depth
   - Formula: `Σ(skill_match_score × proficiency_weight)`

2. **Impact & Trajectory** (20-25%)
   - Scale of past projects (e.g., "handled 50M transactions")
   - Quantifiable achievements (% improvements, revenue impact)
   - Career progression (junior → senior → lead)
   - Formula: Heuristic scoring based on achievement mentions

3. **Domain Expertise** (15-25%)
   - Years in specific domain (payments, ML, operations, etc.)
   - Relevant company experience (Stripe, PayPal, Meta, etc.)
   - Demonstrated understanding of domain challenges
   - Formula: `domain_years / required_domain_years × 100`

4. **Collaboration & Communication** (10-15%)
   - Team leadership experience
   - Mentorship history
   - Cross-functional work evidence
   - Open source / community contributions
   - Formula: Keyword-based scoring ("led", "mentored", "managed")

5. **Culture Fit** (10-15%)
   - Alignment with company values (growth, ownership, collaboration)
   - Learning mindset (continuous skill development)
   - Problem-solving approach
   - Formula: Heuristic based on motivation/achievement patterns

**Entry Point:** `POST /api/roles/{role_id}/analyze-candidates`

**Example Reasoning Output:**
```json
{
  "candidate_id": "ethan_tan_123",
  "role_id": "payments_senior_backend",
  "overall_score": 92,
  "dimensions": [
    {
      "name": "technical_skills",
      "score": 95,
      "weight": 0.40,
      "reasoning": "8/8 required skills matched (Go, Python, PostgreSQL, Kafka all expert level). Built fraud detection system handling 50M transactions—demonstrates advanced distributed systems knowledge."
    },
    {
      "name": "domain_expertise",
      "score": 98,
      "weight": 0.25,
      "reasoning": "8 years in payments domain: Stripe (current), Square, Adyen, PayPal. Deep expertise with payment settlement, processing, and compliance. Far exceeds 5-year requirement."
    },
    {
      "name": "collaboration",
      "score": 88,
      "weight": 0.20,
      "reasoning": "Explicit mentorship of 5 junior engineers. Led cross-functional team for settlement system. Evidence of vendor/partner management."
    },
    {
      "name": "impact",
      "score": 90,
      "weight": 0.10,
      "reasoning": "Quantifiable impact: 40% latency reduction, 99.99% uptime improvement (from 99.5%), $1.5B revenue impact. Demonstrates ability to deliver high-impact work."
    },
    {
      "name": "culture_fit",
      "score": 85,
      "weight": 0.05,
      "reasoning": "Career trajectory shows continuous growth and ownership (junior → senior → lead). Proactive about reliability and optimization. Growth mindset evident."
    }
  ],
  "final_score": 92,
  "reasoning_timeline": [
    {
      "step": "1. PARSE_RESUME",
      "status": "completed",
      "output": "Extracted: 8 years exp, Go/Python/Java, Stripe/Square/Adyen background"
    },
    {
      "step": "2. LOAD_CRITERIA",
      "status": "completed",
      "output": "5-year requirement, technical 40%, domain 25%, leadership 20%, impact 10%, culture 5%"
    },
    {
      "step": "3. RETRIEVE_EVIDENCE",
      "status": "completed",
      "output": "Found 8 technical matches, 2 domain companies, 3 leadership projects"
    },
    {
      "step": "4. SCORE_DIMENSIONS",
      "status": "completed",
      "output": "Tech: 95, Domain: 98, Leadership: 88, Impact: 90, Culture: 85"
    },
    {
      "step": "5. AGGREGATE_SCORE",
      "status": "completed",
      "output": "Weighted aggregate: (95×0.40) + (98×0.25) + (88×0.20) + (90×0.10) + (85×0.05) = 92"
    },
    {
      "step": "6. VALIDATE_LOGIC",
      "status": "completed",
      "output": "Score 92 valid: exceeds threshold, meets all hard gates"
    },
    {
      "step": "7. GENERATE_VERDICT",
      "status": "completed",
      "output": "A-Player (top 15%): Strong cultural and technical alignment"
    }
  ]
}
```

---

### 4. Shortlisting & Verdict Generation

**Workflow**: Candidate scores → Apply gates & thresholds → Generate verdict (A-Player, Strong Maybe, Not Recommended)

**Shortlist Logic:**

**Hard Gates (Must Pass All):**
1. **Score Gate**: Score ≥ percentile threshold (e.g., top 15%)
2. **Tech Stack Gate**: ≥50% of required technical skills present at expert/intermediate level
3. **Experience Gate**: Years of experience ≥ role requirement - 1 year (allows some stretch hires)

**Verdict Categories:**
- **A-Player**: Score 80+, passes all gates, strong culture fit. **Action**: Fast-track to interviews
- **Strong Maybe**: Score 65-79, passes all gates, some skill gaps. **Action**: Interview with focused questions on gaps
- **Not Recommended**: Score <65 or fails gates. **Action**: Hold for future reqs or provide feedback

**Entry Point:** `POST /api/roles/{role_id}/shortlist`

**Example Shortlist Output:**
```json
{
  "role_id": "payments_senior_backend",
  "total_candidates": 12,
  "analysis": {
    "shortlisted_count": 3,
    "percentile_threshold": 80,
    "score_cutoff": 75,
    "tech_stack_requirement": 0.50,
    "experience_required_years": 5
  },
  "shortlisted": [
    {
      "rank": 1,
      "candidate_name": "Ethan Tan",
      "score": 92,
      "verdict": "A-Player",
      "reasoning": "Exceptional fit. 8 years payments domain, expert in all tech skills, strong leadership."
    },
    {
      "rank": 2,
      "candidate_name": "Nisha Verma",
      "score": 76,
      "verdict": "Strong Maybe",
      "reasoning": "Good technical foundation (4 years), but less domain depth. Interview to assess leadership readiness."
    }
  ],
  "not_shortlisted": [
    {
      "candidate_name": "Rahul Batra",
      "score": 42,
      "reason": "Failed tech stack gate (only 25% match: React, basic Node.js). Frontend engineer, not backend-focused.",
      "feedback": "Consider for frontend roles; would benefit from backend system design experience."
    }
  ]
}
```

---

### 5. Candidate Comparison Workflow

**Workflow**: Select 2-3 candidates → Side-by-side comparison → Identify strengths & gaps

**What the agent does:**
- Compares dimension-by-dimension scores
- Highlights unique strengths of each candidate
- Identifies complementary skill sets (for team hiring)
- Suggests interview questions based on gaps
- Recommends ranking order based on role fit

**Entry Point:** `GET /api/compare-candidates?candidate_ids=id1,id2,id3`

**Example Comparison Output:**
```json
{
  "compared_candidates": ["Ethan Tan", "Nisha Verma", "Rahul Batra"],
  "dimensions": {
    "technical_skills": {
      "Ethan Tan": { "score": 95, "strengths": ["Go", "Python", "Distributed systems"], "gaps": [] },
      "Nisha Verma": { "score": 72, "strengths": ["Python", "Django"], "gaps": ["Go", "Kafka missing"] },
      "Rahul Batra": { "score": 25, "strengths": ["React", "JavaScript"], "gaps": ["Backend", "SQL", "System design"] }
    },
    "domain_expertise": {
      "Ethan Tan": { "score": 98, "years": 8, "companies": ["Stripe", "Square", "Adyen"] },
      "Nisha Verma": { "score": 65, "years": 4, "companies": ["Razorpay", "Phonepe"] },
      "Rahul Batra": { "score": 15, "years": 0, "companies": [] }
    }
  },
  "recommendation": "Hire Ethan Tan (A-Player). Interview Nisha Verma if hiring multiple. Rahul better suited for frontend roles."
}
```

---

### 6. External Candidate Enrichment

**Workflow**: Candidate with GitHub/LeetCode link → Fetch public data → Enrich profile

**What the agent does:**
- Fetches GitHub profile: repos, followers, recent activity (PRs, commits, pushes)
- Queries LeetCode: problem-solving stats, ranking, solved problems count
- Validates social presence and activity level
- Scores engagement/learning: "Active contributor to open source", "Recently solved 50+ LeetCode problems"

**Entry Point:** `GET /api/candidates/{candidate_id}/external-stats`

**Example External Stats Output:**
```json
{
  "candidate_id": "ethan_tan_123",
  "github": {
    "username": "ethantandev",
    "public_repos": 15,
    "followers": 120,
    "recent_activity": {
      "commits_last_30_days": 45,
      "pull_requests_last_30_days": 8,
      "issues_opened": 3
    },
    "engagement_score": "High - Active open source contributor"
  },
  "leetcode": {
    "username": "ethantandev",
    "solved_problems": 850,
    "ranking": "Expert - Top 0.1%",
    "recent_activity": "Last solved 3 days ago",
    "engagement_score": "Very High - Regular problem solver"
  },
  "overall_engagement": "Active learner and contributor. Strong external validation of technical skills."
}
```

---

## Usage Examples

### Example 1: Upload Resume and Get Candidate Profile

```bash
curl -X POST http://localhost:8000/api/candidates/upload-resume \
  -F "file=@ethan_tan_resume.pdf"

# Returns: Structured candidate profile with skills, experience, projects, links
```

### Example 2: Upload Job Description and Extract Criteria

```bash
curl -X POST http://localhost:8000/api/roles/upload \
  -F "file=@senior_backend_engineer_jd.pdf"

# Returns: Job criteria with weighted dimensions and required skills
```

### Example 3: Score All Candidates for a Role

```bash
curl -X POST http://localhost:8000/api/roles/payments-backend/analyze-candidates

# Returns: Candidate scores with dimension breakdown and reasoning timeline
```

### Example 4: Shortlist Candidates

```bash
curl -X GET http://localhost:8000/api/roles/payments-backend/shortlist

# Returns: A-Players, Strong Maybes, Not Recommended with verdicts
```

### Example 5: Compare Candidates Side-by-Side

```bash
curl -X GET "http://localhost:8000/api/compare-candidates?candidate_ids=ethan_tan,nisha_verma,rahul_batra"

# Returns: Dimension-by-dimension comparison with ranking
```

---

## Scoring Parameters & Weights

**Default Scoring Weights** (by role):

### Backend/Systems Engineer Role
- Technical Skills: 40%
- Domain Expertise: 25%
- Collaboration: 20%
- Impact & Trajectory: 10%
- Culture Fit: 5%

### Product Manager Role
- Domain Expertise: 30%
- Impact & Trajectory: 25%
- Collaboration: 20%
- Technical Skills: 15%
- Culture Fit: 10%

### Data Scientist Role
- Technical Skills: 35%
- Impact & Trajectory: 30%
- Domain Expertise: 20%
- Collaboration: 10%
- Culture Fit: 5%

### Operations/Supply Chain Role
- Domain Expertise: 30%
- Collaboration: 25%
- Impact & Trajectory: 25%
- Technical Skills: 15%
- Culture Fit: 5%

---

## System Architecture

**Components:**
- **Frontend**: React 18 + TypeScript, Tailwind CSS (candidate profiles, comparison modal, verdict panel)
- **Backend**: FastAPI + Pydantic v2, SQLite database
- **LLM**: APlayer agent → AWS Bedrock Claude 3 → OpenAI GPT-4 (fallback chain)
- **External APIs**: GitHub REST API, LeetCode GraphQL, httpx async client
- **PDF Generation**: ReportLab for styled resume rendering

**Data Flow:**
```
Resume Upload → LLM Parsing → Candidate Model (SQLite)
   ↓
JD Upload → Agent-Based Extraction → Role Model (SQLite)
   ↓
Analyze Candidates → Score Each Dimension → Aggregate Score → Verdict
   ↓
Shortlist & Compare → Generate Recommendations
```

---

## Configuration & Customization

**Environment Variables** (backend/.env):
```
OPENAI_API_KEY=...          # Fallback LLM
AWS_ACCESS_KEY_ID=...       # Bedrock access
AWS_SECRET_ACCESS_KEY=...
AWS_REGION=us-east-1

GITHUB_TOKEN=...            # GitHub API access
LEETCODE_GRAPHQL_URL=...    # LeetCode API endpoint

DATABASE_URL=sqlite:///./app.db
```

**Tuning Parameters** (backend/app/config.py):
- `SHORTLIST_PERCENTILE`: Top X% threshold (default: 15%)
- `SCORE_CUTOFF`: Minimum score for shortlisting (default: 75)
- `TECH_STACK_THRESHOLD`: % of required skills needed (default: 50%)
- `DIMENSION_WEIGHTS`: Role-specific scoring weights

---

## Future Enhancements

- [ ] Multi-round candidate interviews with AI-generated follow-up questions
- [ ] Bulk candidate import from ATS systems
- [ ] Interview schedule optimization
- [ ] Offer negotiation recommendations based on market data
- [ ] Diversity & inclusion analytics
- [ ] Candidate communication templates (offer, rejection, follow-up)

---

## Support & Documentation

- **Backend API Docs**: `http://localhost:8000/docs` (FastAPI Swagger)
- **Frontend**: `http://localhost:5173` (Vite dev server)
- **Test Data**: 12 sample resumes in `backend/data/resumes/` (4 roles × 3 tiers)
- **PDF Samples**: Generated PDFs in `backend/data/resumes/pdf/`

---

**Last Updated**: May 2026  
**System Version**: 1.0 (MVP complete with scoring, shortlisting, comparison, and external stats)
