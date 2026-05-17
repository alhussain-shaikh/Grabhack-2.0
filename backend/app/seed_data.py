from typing import List

from .models import Candidate, Criterion, HistoricalProfile, Role


GRAB_PRINCIPLES = [
    "Heart: makes decisions that improve customer and partner outcomes",
    "Hunger: raises the bar and pursues ambitious operating goals",
    "Honour: earns trust through reliable, explainable decisions",
    "Humility: learns from evidence and works well across teams",
]


ROLES: List[Role] = [
    Role(
        id="senior-software-engineer-payments",
        title="Senior Software Engineer, Payments",
        level="L5",
        department="Grab Financial Group",
        location="Singapore",
        grab_principles=GRAB_PRINCIPLES,
        criteria=[
            Criterion(
                id="technical",
                label="Technical depth",
                description="Distributed systems, payments infrastructure, reliability",
                weight=30,
            ),
            Criterion(
                id="impact",
                label="Impact and ownership",
                description="Measurable outcomes, scope, business-critical delivery",
                weight=25,
            ),
            Criterion(
                id="trajectory",
                label="Career trajectory",
                description="Growth velocity, promotions, scope expansion",
                weight=20,
            ),
            Criterion(
                id="collaboration",
                label="Collaboration",
                description="Cross-functional work, stakeholder management, mentoring",
                weight=15,
            ),
            Criterion(
                id="culture",
                label="Culture fit",
                description="Grab principles alignment: heart, hunger, honour, humility",
                weight=10,
            ),
        ],
    ),
    Role(
        id="product-manager-merchant-onboarding",
        title="Product Manager, Merchant Onboarding",
        level="L5",
        department="Merchant Operations",
        location="Jakarta / Singapore",
        grab_principles=GRAB_PRINCIPLES,
        criteria=[
            Criterion(
                id="technical",
                label="Product and domain depth",
                description="Merchant funnel, onboarding workflows, activation, experimentation",
                weight=25,
            ),
            Criterion(
                id="impact",
                label="Business impact",
                description="Conversion lift, activation speed, partner quality, operational leverage",
                weight=25,
            ),
            Criterion(
                id="trajectory",
                label="Career trajectory",
                description="Scope expansion, product ownership, strategic judgment",
                weight=15,
            ),
            Criterion(
                id="collaboration",
                label="Stakeholder leadership",
                description="Operations, sales, risk, design, engineering, and country teams",
                weight=20,
            ),
            Criterion(
                id="culture",
                label="Grab principles fit",
                description="Customer heart, ownership hunger, trustworthy decisions",
                weight=15,
            ),
        ],
    ),
    Role(
        id="data-scientist-credit-collections",
        title="Data Scientist, Credit Collections",
        level="L4/L5",
        department="Financial Risk",
        location="Kuala Lumpur",
        grab_principles=GRAB_PRINCIPLES,
        criteria=[
            Criterion(
                id="technical",
                label="Analytical and modeling depth",
                description="Credit risk, repayment prediction, experimentation, SQL/Python rigor",
                weight=30,
            ),
            Criterion(
                id="impact",
                label="Recovery impact",
                description="Debt recovery, delinquency reduction, customer-safe interventions",
                weight=25,
            ),
            Criterion(
                id="trajectory",
                label="Career trajectory",
                description="Growth in analytical ownership and ambiguous problem solving",
                weight=15,
            ),
            Criterion(
                id="collaboration",
                label="Policy and ops partnership",
                description="Collections operations, compliance, product, and risk stakeholders",
                weight=15,
            ),
            Criterion(
                id="culture",
                label="Responsible AI fit",
                description="Fairness, explainability, empathy, and operational accountability",
                weight=15,
            ),
        ],
    ),
    Role(
        id="operations-manager-logistics-marketplace",
        title="Operations Manager, Logistics Marketplace",
        level="L5",
        department="Mobility and Deliveries",
        location="Bangkok",
        grab_principles=GRAB_PRINCIPLES,
        criteria=[
            Criterion(
                id="technical",
                label="Operational systems depth",
                description="Marketplace dynamics, routing, dispatch, SLA, incident response",
                weight=25,
            ),
            Criterion(
                id="impact",
                label="Operational impact",
                description="Reliability, cost, fulfillment, driver-partner and customer outcomes",
                weight=30,
            ),
            Criterion(
                id="trajectory",
                label="Career trajectory",
                description="Increasing ownership of city, regional, or marketplace operations",
                weight=15,
            ),
            Criterion(
                id="collaboration",
                label="Cross-functional execution",
                description="Local ops, product, analytics, comms, and support coordination",
                weight=20,
            ),
            Criterion(
                id="culture",
                label="Grab principles fit",
                description="High-judgment execution with heart for partners and users",
                weight=10,
            ),
        ],
    ),
]

ROLE = ROLES[0]


CANDIDATES: List[Candidate] = [
    Candidate(
        id="cand-priya-nair",
        name="Priya Nair",
        current_role="Staff Engineer, Stripe",
        years_experience=7,
        tags=["Payments", "Go", "Distributed"],
        education="B.Tech Computer Science, IIT Bombay, 2017",
        skills=[
            "Go",
            "Kafka",
            "Cassandra",
            "gRPC",
            "PostgreSQL",
            "Kubernetes",
            "PCI-DSS",
        ],
        experience=[
            "Led migration of payment core to event-sourced architecture handling 3B transactions per day.",
            "Designed a multi-currency ledger system that reduced settlement errors by 40%.",
            "Mentored 4 engineers to senior promotions in 2 years.",
            "Drove Stripe India launch across product, risk, compliance, and infrastructure teams.",
        ],
        resume_text=(
            "Priya Nair\nStaff Engineer, Stripe\nLed migration of payment core to "
            "event-sourced architecture handling 3B transactions per day. Designed "
            "multi-currency ledger reducing settlement errors by 40%. Mentored 4 "
            "engineers to senior promotions. Skills: Go, Kafka, Cassandra, gRPC, "
            "PostgreSQL, Kubernetes, PCI-DSS. Education: IIT Bombay."
        ),
    ),
    Candidate(
        id="cand-marcus-tan",
        name="Marcus Tan",
        current_role="Senior Engineer, Shopee",
        years_experience=5,
        tags=["E-commerce", "Java", "Microservices"],
        education="B.Sc. Computer Science, National University of Singapore, 2019",
        skills=["Java", "Spring Boot", "MySQL", "Redis", "Docker", "Jenkins"],
        experience=[
            "Built order management service handling 500K orders per day.",
            "Implemented circuit breaker patterns that reduced cascade failures by 70%.",
            "Maintained Java, Spring Boot, MySQL, and Redis services.",
            "Participated in on-call rotations and two cross-team reliability reviews per quarter.",
        ],
        resume_text=(
            "Marcus Tan\nSenior Engineer, Shopee\nBuilt order management service "
            "handling 500K orders per day. Implemented circuit breakers reducing "
            "cascade failures by 70%. Java, Spring Boot, MySQL, Redis, Docker. "
            "Education: National University of Singapore."
        ),
    ),
    Candidate(
        id="cand-arjun-mehta",
        name="Arjun Mehta",
        current_role="Software Engineer, Tata Consultancy Services",
        years_experience=3,
        tags=["Banking", "Python", "REST APIs"],
        education="B.E. Information Technology, VIT, 2021",
        skills=["Python", "REST APIs", "SQL", "Selenium", "JIRA"],
        experience=[
            "Developed REST APIs for a banking client.",
            "Maintained legacy COBOL migration scripts.",
            "Automated Selenium test suites with Python.",
            "Participated in client-facing requirement workshops.",
        ],
        resume_text=(
            "Arjun Mehta\nSoftware Engineer, Tata Consultancy Services\nDeveloped "
            "REST APIs for a banking client. Maintained legacy COBOL migration "
            "scripts. Automated Selenium test suites with Python. Skills: Python, "
            "REST APIs, SQL, Selenium, JIRA. Education: VIT."
        ),
    ),
    Candidate(
        id="cand-sofia-wijaya",
        name="Sofia Wijaya",
        current_role="Senior Product Manager, Tokopedia Merchant Growth",
        years_experience=6,
        tags=["Merchant", "Onboarding", "Experimentation"],
        education="B.A. Economics, Universitas Indonesia, 2018",
        skills=[
            "Product strategy",
            "Funnel analysis",
            "SQL",
            "Experimentation",
            "Merchant onboarding",
            "Stakeholder management",
        ],
        experience=[
            "Owned merchant onboarding funnel and lifted first-30-day activation by 22%.",
            "Launched KYC workflow redesign with risk, sales, design, and engineering teams.",
            "Reduced manual operations review volume by 31% through better merchant quality checks.",
            "Built weekly funnel review operating cadence across country and category teams.",
        ],
        resume_text=(
            "Sofia Wijaya\nSenior Product Manager, Tokopedia Merchant Growth\nOwned "
            "merchant onboarding funnel and lifted first-30-day activation by 22%. "
            "Launched KYC workflow redesign with risk, sales, design, and engineering "
            "teams. Reduced manual operations review volume by 31%. Skills: Product "
            "strategy, funnel analysis, SQL, experimentation, merchant onboarding."
        ),
    ),
    Candidate(
        id="cand-daniel-koh",
        name="Daniel Koh",
        current_role="Data Scientist, Digital Lending Risk",
        years_experience=5,
        tags=["Credit Risk", "Python", "Collections"],
        education="M.Sc. Statistics, University of Malaya, 2019",
        skills=[
            "Python",
            "SQL",
            "XGBoost",
            "Credit risk",
            "Repayment prediction",
            "Experimentation",
            "Model monitoring",
        ],
        experience=[
            "Built repayment propensity model that improved collections recovery by 14%.",
            "Designed delinquency segmentation for customer-safe outreach and payment plans.",
            "Partnered with compliance and operations to explain model drivers to agents.",
            "Reduced false-positive high-risk flags by 18% through model monitoring.",
        ],
        resume_text=(
            "Daniel Koh\nData Scientist, Digital Lending Risk\nBuilt repayment propensity "
            "model that improved collections recovery by 14%. Designed delinquency "
            "segmentation for customer-safe outreach and payment plans. Partnered with "
            "compliance and operations to explain model drivers. Skills: Python, SQL, "
            "XGBoost, credit risk, repayment prediction, experimentation."
        ),
    ),
    Candidate(
        id="cand-nattapong-chai",
        name="Nattapong Chai",
        current_role="Regional Operations Manager, Logistics Marketplace",
        years_experience=8,
        tags=["Logistics", "Marketplace", "SLA"],
        education="B.B.A. Operations Management, Chulalongkorn University, 2016",
        skills=[
            "Marketplace operations",
            "Routing",
            "Dispatch",
            "SLA management",
            "Incident response",
            "Cost optimization",
        ],
        experience=[
            "Owned delivery SLA recovery program across 4 cities and improved fulfillment by 11%.",
            "Led incident response war room for dispatch failures with product, analytics, and support.",
            "Reduced driver-partner idle time by 9% through marketplace supply balancing.",
            "Managed weekly reliability reviews for city operations and regional leadership.",
        ],
        resume_text=(
            "Nattapong Chai\nRegional Operations Manager, Logistics Marketplace\nOwned "
            "delivery SLA recovery program across 4 cities and improved fulfillment by "
            "11%. Led incident response war room for dispatch failures with product, "
            "analytics, and support. Reduced driver-partner idle time by 9%. Skills: "
            "marketplace operations, routing, dispatch, SLA management."
        ),
    ),
]


HISTORICAL_PROFILES: List[HistoricalProfile] = [
    HistoricalProfile(
        id="hist-payment-platform-builder",
        title="Top 10% payment platform builder",
        patterns=[
            "Designed high-throughput ledger or payment processing systems.",
            "Owned reliability and reconciliation outcomes with quantified error reduction.",
            "Worked across risk, compliance, product, and infrastructure teams.",
        ],
        outcomes=[
            "Faster launch of regional payment products.",
            "Lower settlement defects and fewer manual reconciliation escalations.",
        ],
        document=(
            "A high-performing Grab payment engineer usually shows ledger, settlement, "
            "event streaming, reliability, compliance, and cross-functional launch signals."
        ),
    ),
    HistoricalProfile(
        id="hist-distributed-systems-lead",
        title="Distributed systems technical lead",
        patterns=[
            "Built services at hundreds of thousands to billions of daily events.",
            "Explained tradeoffs in event sourcing, queues, databases, and failure isolation.",
            "Improved incident posture through observability and reliability patterns.",
        ],
        outcomes=[
            "Higher system availability.",
            "Reduced blast radius for operational incidents.",
        ],
        document=(
            "Strong L5 engineering hires show distributed-systems depth, measurable "
            "operational impact, and evidence of owning ambiguous technical choices."
        ),
    ),
    HistoricalProfile(
        id="hist-growth-mentor",
        title="High-trajectory engineering multiplier",
        patterns=[
            "Mentored engineers into broader ownership.",
            "Expanded scope through launches or platform ownership.",
            "Demonstrated repeatable collaboration with non-engineering partners.",
        ],
        outcomes=[
            "Improved team leverage.",
            "More dependable cross-functional execution.",
        ],
        document=(
            "A-players show growth velocity, mentoring impact, ownership beyond task "
            "execution, and durable trust with product, operations, compliance, and risk."
        ),
    ),
    HistoricalProfile(
        id="hist-merchant-onboarding-pm",
        title="Merchant onboarding product leader",
        patterns=[
            "Improved onboarding conversion, activation speed, or partner quality.",
            "Balanced merchant experience with risk, compliance, sales, and operations needs.",
            "Used funnel data and experiments to remove high-friction workflow steps.",
        ],
        outcomes=[
            "More quality merchants activated with lower manual operations load.",
            "Shorter time-to-live for merchant partners.",
        ],
        document=(
            "Strong merchant onboarding product hires show funnel ownership, marketplace "
            "judgment, workflow simplification, experimentation, and stakeholder leadership."
        ),
    ),
    HistoricalProfile(
        id="hist-credit-collections-data-scientist",
        title="Credit collections data scientist",
        patterns=[
            "Built repayment, delinquency, or credit-risk prediction models.",
            "Used explainable segmentation to personalize collections outreach.",
            "Partnered with operations and compliance to protect customer experience.",
        ],
        outcomes=[
            "Higher recovery rates with less aggressive intervention.",
            "Lower delinquency and more sustainable repayment plans.",
        ],
        document=(
            "High-performing collections data scientists combine SQL, Python, modeling, "
            "experimentation, explainability, behavioral segmentation, and empathy."
        ),
    ),
    HistoricalProfile(
        id="hist-logistics-marketplace-operator",
        title="Logistics marketplace operator",
        patterns=[
            "Owned dispatch, routing, SLA, reliability, or cost outcomes.",
            "Resolved incidents across local ops, product, analytics, and support.",
            "Balanced driver-partner supply, customer promise, and marketplace efficiency.",
        ],
        outcomes=[
            "Improved fulfillment reliability and marketplace health.",
            "Reduced operational escalations and cost leakage.",
        ],
        document=(
            "Strong logistics operations hires show marketplace systems thinking, incident "
            "response, stakeholder coordination, partner empathy, and quantified reliability impact."
        ),
    ),
]
