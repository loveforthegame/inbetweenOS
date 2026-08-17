"""Six hand labelled pairs of person and job ad, for calibrating the score.

Each case carries the reason for its label, because the label is a human judgement and a
judgement without its reason cannot be argued with later.

Be straight about what these prove. Six cases show the formula agrees with a considered
read on six cases. They do not show the number is right in general. QA against real
postings is the other half of that, and neither half replaces the other.

Written as plain Python rather than JSON so the reasons can sit next to the data.
"""
from __future__ import annotations

from typing import Any

# --------------------------------------------------------------------------- the people

PM = {
    "band": (2, 4),
    "families": ["product"],
    "domains": ["b2b-saas", "b2c-consumer"],
    "chunks": [
        ("Product Manager, Checkout", "Owned the checkout funnel at a B2B SaaS billing product. Ran a/b testing on the payment step and lifted conversion.", "amplitude · sql"),
        ("Associate Product Manager, Activation", "Owned onboarding and activation for a consumer app. Wrote the product strategy and the roadmap for the first year.", "mixpanel · figma"),
        ("Growth experiments", "Ran weekly experimentation across signup and retention. Aligned engineering, design and sales on what shipped each sprint.", "a/b testing"),
        ("User research programme", "Ran user research interviews every fortnight and fed findings into the roadmap.", "figma"),
    ],
}

BACKEND = {
    "band": (3, 5),
    "families": ["software"],
    "domains": ["b2b-saas"],
    "chunks": [
        ("Backend Engineer, Payments", "Built payment services in Python on Postgres. Moved the ledger onto Kafka for a B2B SaaS platform.", "python · postgres · kafka"),
        ("API platform", "Owned the REST API and the microservices behind it. Ran the ci/cd pipeline on Docker and Kubernetes.", "docker · kubernetes"),
        ("Search rework", "Rebuilt product search on Elasticsearch and cut p95 latency.", "elasticsearch · redis"),
    ],
}

DATA = {
    "band": (3, 6),
    "families": ["data"],
    "domains": ["b2c-consumer"],
    "chunks": [
        ("Data Engineer, Analytics", "Built the warehouse on Snowflake with dbt models and Airflow schedules for a consumer marketplace.", "snowflake · dbt · airflow"),
        ("Event pipeline", "Streamed product events through Kafka into Spark jobs and served them in Looker.", "kafka · spark · looker"),
        ("Metric layer", "Wrote the SQL that every dashboard reads, and the tests that keep it honest.", "sql · tableau"),
    ],
}

# --------------------------------------------------------------------------- the ads

PM_SAAS_AD = """Senior Product Manager, Billing

We are a B2B SaaS company building billing and checkout for other software companies.

Requirements
- 3 to 5 years in product management
- Strong product strategy and roadmap ownership
- Comfortable with a/b testing and experimentation
- SQL and Amplitude or Mixpanel
- Stakeholder management across engineering and design

Nice to have
- User research experience
- Payments or checkout background
"""

BACKEND_SAAS_AD = """Senior Backend Engineer

An enterprise software company building developer tools.

Requirements
- 4 to 6 years building backend services
- Python and Postgres in production
- Kafka or similar event streaming
- Docker, Kubernetes, CI/CD

Nice to have
- Microservices at scale
- Redis
"""

DATA_AD = """Data Engineer

A consumer marketplace. We move a lot of events.

Requirements
- 3 to 6 years in data engineering
- dbt, Airflow and Snowflake
- Strong SQL
- Spark for batch jobs

Nice to have
- Looker
"""

SALES_AD = """Director of Sales

Requirements
- 10 to 15 years in enterprise sales
- Quota ownership above 5 million dollars
- Salesforce CRM discipline
- Managing a team of account executives
"""

IOS_AD = """Senior iOS Engineer

A consumer app company.

Requirements
- 5 to 8 years shipping iOS apps
- Swift and the iOS SDK
- React Native a plus
"""

ML_STAFF_AD = """Staff Machine Learning Engineer

Requirements
- 10 or more years in machine learning
- PyTorch and TensorFlow in production
- Computer vision and NLP at scale
- Leading a team of research engineers
"""


def _job(title: str, company: str, description: str, family: str | None,
         years: tuple[int | None, int | None], level: str | None) -> dict[str, Any]:
    return {
        "title": title,
        "company_name": company,
        "description": description,
        "role_family": family,
        "seniority": level,
        "years_min": years[0],
        "years_max": years[1],
        "city": "Bengaluru",
        "remote": False,
        "pay_min": None,
        "pay_max": None,
        "is_startup": True,
        "age_days": 2,
        "posted_days": 2,
    }


CASES: list[dict[str, Any]] = [
    {
        "name": "PM to a B2B SaaS billing PM role",
        "label": "good",
        "why": "Same family, inside the band, same kind of company, and the ad's named "
               "skills are things this person has actually done.",
        "person": PM,
        "job": _job("Senior Product Manager, Billing", "Bill Co", PM_SAAS_AD, "product", (3, 5), "senior"),
    },
    {
        "name": "Backend engineer to a backend role at a dev tools company",
        "label": "good",
        "why": "Same family, band overlaps, same kind of company, and every required "
               "skill appears in their chunks.",
        "person": BACKEND,
        "job": _job("Senior Backend Engineer", "Dev Tools Inc", BACKEND_SAAS_AD, "software", (4, 6), "senior"),
    },
    {
        "name": "Data engineer to a marketplace data role",
        "label": "good",
        "why": "Same family, same band, same kind of company, and the whole stack matches.",
        "person": DATA,
        "job": _job("Data Engineer", "Market Co", DATA_AD, "data", (3, 6), "mid"),
    },
    {
        "name": "PM to a Director of Sales role",
        "label": "bad",
        "why": "Wrong family, three times the years, and nothing in the ad is anything "
               "they have done.",
        "person": PM,
        "job": _job("Director of Sales", "Enterprise Co", SALES_AD, "sales", (10, 15), "director"),
    },
    {
        "name": "Data engineer to a senior iOS role",
        "label": "bad",
        "why": "Wrong family, above the band, and the skills are a different craft.",
        "person": DATA,
        "job": _job("Senior iOS Engineer", "App Co", IOS_AD, "software", (5, 8), "senior"),
    },
    {
        "name": "PM to a staff ML engineer role",
        "label": "bad",
        "why": "Wrong family, ten years against two to four, and the skills are research "
               "engineering.",
        "person": PM,
        "job": _job("Staff Machine Learning Engineer", "Model Co", ML_STAFF_AD, "ai-ml", (10, None), "staff"),
    },
]


def kb_text(person: dict[str, Any]) -> str:
    """Joined exactly the way `scoring_svc.kb_text` joins it, so the fixture exercises the
    real thing rather than a tidier version of it."""
    return "\n".join(f"{t} {b} {tech}" for t, b, tech in person["chunks"])
