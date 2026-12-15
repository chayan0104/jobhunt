"""Mock ATS payloads in each provider's exact native JSON shape.

These exercise the real parsers, so `--mock` tests everything except the
HTTP hop. Includes deliberate junk (wrong seniority, wrong city, wrong
function, stale posting, an unlisted Ashby draft) so the filters have
something to actually reject.

Dates are computed relative to *now*, never hardcoded. A fixture with a
hardcoded date silently ages past `max_age_days` and one day your demo
returns zero jobs for no visible reason. `_STALE` is the only old one, and
it is old on purpose.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from .fetch import parse_greenhouse, parse_lever, parse_ashby, Job


def _ago(days: int) -> datetime:
    return datetime.now(timezone.utc) - timedelta(days=days)


def _gh(days: int) -> str:
    """Greenhouse: ISO 8601 with an offset."""
    return _ago(days).strftime("%Y-%m-%dT%H:%M:%S-04:00")


def _lever(days: int) -> int:
    """Lever: epoch MILLISECONDS. Seconds here silently dates every posting
    to 1970 and the freshness filter eats the entire board."""
    return int(_ago(days).timestamp() * 1000)


def _ashby(days: int) -> str:
    return _ago(days).strftime("%Y-%m-%dT%H:%M:%S.000Z")


STALE_DAYS = 280   # comfortably past any sane max_age_days

_DEVOPS_JD = """<p>We are building the internal delivery platform for our cloud services.</p>
<p><strong>What you'll do</strong></p><ul>
<li>Own CI/CD pipelines (Jenkins) for dozens of services on AWS EKS</li>
<li>Provision infrastructure with Terraform and operate Kubernetes with Helm</li>
<li>Own reliability: on-call, incident response, release management and rollback</li></ul>
<p><strong>What we look for</strong></p><ul>
<li>4+ years in DevOps / platform / SRE roles</li>
<li>Strong AWS, Kubernetes, Docker and Linux fundamentals</li>
<li>Experience with observability (Prometheus, Grafana) and DevSecOps scanning (Trivy, SonarQube)</li></ul>"""

_STAFF_JD = """<p>As a Staff DevOps Engineer you will set multi-year platform direction
across three teams, mentor senior engineers, and own architecture for our
petabyte-scale storage layer.</p><ul><li>10+ years of experience required</li>
<li>Proven track record leading org-wide migrations</li></ul>"""

_FRONTEND_JD = """<p>Build delightful UI in React and TypeScript. Own our design
system, animations and accessibility work.</p>"""

GREENHOUSE = {
    "acme-edge": {"jobs": [
        # keeper: right level, right city, fresh
        {"id": 5501001, "title": "DevOps Engineer, Cloud Platform",
         "absolute_url": "https://boards.greenhouse.io/acme-edge/jobs/5501001",
         "location": {"name": "Bangalore, India"},
         "updated_at": _gh(2), "content": _DEVOPS_JD},
        # junk: wrong seniority
        {"id": 5501002, "title": "Staff DevOps Engineer, Storage",
         "absolute_url": "https://boards.greenhouse.io/acme-edge/jobs/5501002",
         "location": {"name": "Bengaluru, KA"},
         "updated_at": _gh(3), "content": _STAFF_JD},
        # junk: wrong function
        {"id": 5501003, "title": "Enterprise Account Executive",
         "absolute_url": "https://boards.greenhouse.io/acme-edge/jobs/5501003",
         "location": {"name": "Mumbai, India"},
         "updated_at": _gh(4),
         "content": "<p>Own a $3M quota selling to CIOs.</p>"},
        # junk: wrong city, and not remote
        {"id": 5501004, "title": "Cloud Engineer, Payments",
         "absolute_url": "https://boards.greenhouse.io/acme-edge/jobs/5501004",
         "location": {"name": "San Francisco, CA"},
         "updated_at": _gh(1), "content": _DEVOPS_JD},
        # junk: would pass every other gate, but it is ancient
        {"id": 5501005, "title": "Senior DevOps Engineer, Platform",
         "absolute_url": "https://boards.greenhouse.io/acme-edge/jobs/5501005",
         "location": {"name": "Remote - India"},
         "updated_at": _gh(STALE_DAYS), "content": _DEVOPS_JD},
    ]},
    "novapay": {"jobs": [
        # keeper: SRE is an explicit target title in config.yaml
        {"id": 7702001, "title": "Site Reliability Engineer, Core Infra",
         "absolute_url": "https://boards.greenhouse.io/novapay/jobs/7702001",
         "location": {"name": "Bengaluru, India"},
         "updated_at": _gh(1),
         "content": _DEVOPS_JD + "<p>Bash, Python, Grafana. Hybrid, 3 days in office.</p>"},
        # junk: wrong discipline
        {"id": 7702002, "title": "Frontend Engineer, Design Systems",
         "absolute_url": "https://boards.greenhouse.io/novapay/jobs/7702002",
         "location": {"name": "Bengaluru, India"},
         "updated_at": _gh(2), "content": _FRONTEND_JD},
    ]},
}

LEVER = {
    "quantstack": [
        {"id": "a1b2c3d4-1111-4aaa-9999-000000000001",
         "text": "Platform Engineer (Kubernetes)",
         "hostedUrl": "https://jobs.lever.co/quantstack/a1b2c3d4-1111-4aaa-9999-000000000001",
         "applyUrl": "https://jobs.lever.co/quantstack/a1b2c3d4-1111-4aaa-9999-000000000001/apply",
         "categories": {"location": "Bangalore", "team": "Infrastructure",
                        "commitment": "Full-time"},
         "createdAt": _lever(2),
         "descriptionPlain": "We run a managed Kubernetes platform for product teams. "
                             "You will own CI/CD templates, Helm charts and cluster upgrades.",
         "lists": [{"text": "Requirements",
                    "content": "<li>4-6 years DevOps / platform experience</li>"
                               "<li>Strong AWS, Terraform and Kubernetes fundamentals</li>"
                               "<li>Comfort with Jenkins, Docker and Prometheus</li>"}],
         "additionalPlain": "We interview with one system design round and one "
                            "pair-programming round. No take-home."},
        {"id": "a1b2c3d4-1111-4aaa-9999-000000000002",
         "text": "Engineering Manager, Platform",
         "hostedUrl": "https://jobs.lever.co/quantstack/a1b2c3d4-1111-4aaa-9999-000000000002",
         "categories": {"location": "Bangalore", "team": "Platform",
                        "commitment": "Full-time"},
         "createdAt": _lever(3),
         "descriptionPlain": "Lead a team of 8 engineers. 5+ years of people management required.",
         "lists": []},
        {"id": "a1b2c3d4-1111-4aaa-9999-000000000003",
         "text": "Site Reliability Engineer",
         "hostedUrl": "https://jobs.lever.co/quantstack/a1b2c3d4-1111-4aaa-9999-000000000003",
         "categories": {"location": "Remote (India)", "team": "SRE",
                        "commitment": "Full-time"},
         "createdAt": _lever(1),
         "descriptionPlain": "Own SLOs, on-call and incident response for a "
                             "multi-region Kubernetes fleet. Terraform, Prometheus, Jenkins.",
         "lists": [{"text": "Nice to have",
                    "content": "<li>CDN or edge networking background</li>"}]},
    ],
}

ASHBY = {
    "helioscale": {"jobs": [
        {"id": "9f8e7d6c-2222-4bbb-8888-000000000001",
         "title": "Cloud Infrastructure Engineer",
         "location": "Bengaluru, India", "isListed": True,
         "jobUrl": "https://jobs.ashbyhq.com/helioscale/9f8e7d6c-2222-4bbb-8888-000000000001",
         "publishedAt": _ashby(1),
         "compensation": {"compensationTierSummary": "₹32L – ₹48L"},
         "descriptionPlain": "Build and operate our AWS landing zone and EKS clusters. "
                             "You will automate provisioning with Terraform, harden "
                             "IAM/VPC guardrails and cut deploy risk across services. "
                             "We use AWS, EKS and Terraform. 4+ years experience."},
        {"id": "9f8e7d6c-2222-4bbb-8888-000000000002",
         "title": "Cloud Infrastructure Engineer",
         "location": "Bengaluru, India", "isListed": False,
         "jobUrl": "https://jobs.ashbyhq.com/helioscale/unlisted",
         "publishedAt": _ashby(1),
         "descriptionPlain": "Draft posting that should never surface."},
        {"id": "9f8e7d6c-2222-4bbb-8888-000000000003",
         "title": "Data Scientist, Growth",
         "location": "Bengaluru, India", "isListed": True,
         "jobUrl": "https://jobs.ashbyhq.com/helioscale/9f8e7d6c-2222-4bbb-8888-000000000003",
         "publishedAt": _ashby(2),
         "descriptionHtml": "<p>Causal inference, experimentation, SQL &amp; Python.</p>"},
    ]},
}


def fetch_all_mock(companies=None) -> list[Job]:
    jobs: list[Job] = []
    for slug, body in GREENHOUSE.items():
        jobs += parse_greenhouse(slug, slug.replace("-", " ").title(), body)
    for slug, body in LEVER.items():
        jobs += parse_lever(slug, slug.title(), body)
    for slug, body in ASHBY.items():
        jobs += parse_ashby(slug, slug.title(), body)
    print(f"  [mock] {len(jobs)} postings from {len(GREENHOUSE) + len(LEVER) + len(ASHBY)} boards")
    return jobs
