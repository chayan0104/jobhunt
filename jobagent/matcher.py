"""Deterministic multi-dimension 0-10 rubric scorer. No API key, fully reproducible.

Dimensions (weights are tunable under config.yaml > scoring.weights):
  title        - closeness to target titles / role families
  skills       - stack areas present (AWS, EKS, Kubernetes, Terraform, CI/CD, DevSecOps ...)
  seniority    - years requested vs. your 4-8 year band; management language is penalised
  domain       - BFSI / fintech / enterprise signals
  location     - preferred Indian cities, India-remote eligibility
  arrangement  - remote > hybrid > on-site
Penalties: contract / C2H / internship wording.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Optional

from jobagent.fetch import Job
from jobagent.prefilter import INDIA_RE, REMOTE_RE

DEFAULT_WEIGHTS = {
    "title": 0.20,
    "skills": 0.30,
    "seniority": 0.15,
    "domain": 0.10,
    "location": 0.15,
    "arrangement": 0.10,
}

SKILL_GROUPS: dict[str, str] = {
    "AWS": r"\baws\b|amazon web services|\beks\b|\bec2\b|\bcloudwatch\b",
    "Kubernetes": r"\bkubernetes\b|\bk8s\b|\bhelm\b|\beks\b",
    "terraform/IaC": r"\bterraform\b|\bterragrunt\b|\bopentofu\b|infrastructure as code|\biac\b",
    "CI/CD": r"\bci/?cd\b|\bci-cd\b|\bjenkins\b|gitlab ci|github actions|continuous (?:integration|delivery|deployment)|\bargo ?cd\b",
    "containers": r"\bdocker\b|\bcontainer(?:s|ization)?\b",
    "DevSecOps": r"devsecops|\bsast\b|\bdast\b|\bsca\b|\btrivy\b|\bcheckov\b|sonarqube|checkmarx|fortify|black ?duck|\bowasp\b|security scan",
    "Observability": r"prometheus|grafana|dynatrace|cloudwatch|datadog|observability|\bmonitoring\b|splunk",
    "Linux": r"\blinux\b|\brhel\b|red hat|\bbash\b|\bshell\b",
    "Scripting": r"\bpython\b|\bgroovy\b|\bscripting\b|\bautomation\b",
    "SRE/incident": r"\bsre\b|site reliability|incident|\brca\b|on-?call|production support|\bslo\b|\bsli\b",
}
_SKILL_RE = {name: re.compile(pat, re.I) for name, pat in SKILL_GROUPS.items()}

GAP_TERMS: dict[str, str] = {
    "GCP": r"\bgcp\b|google cloud|\bgke\b|bigquery",
    "Azure": r"\bazure\b|\baks\b",
    "Ansible": r"\bansible\b",
    "Pulumi": r"\bpulumi\b",
    "Kafka": r"\bkafka\b",
    "Java": r"\bjava\b",
    "Go": r"\bgolang\b",
    "Snowflake": r"\bsnowflake\b",
    "OpenShift": r"\bopenshift\b",
}
_GAP_RE = {name: re.compile(pat, re.I) for name, pat in GAP_TERMS.items()}

TITLE_FAMILY_RE = re.compile(
    r"devops|devsecops|\bsre\b|site reliability|platform|cloud|infrastructure|release engineer|"
    r"kubernetes|\beks\b|ci/cd|reliability|\baws\b",
    re.I,
)
BFSI_RE = re.compile(
    r"\b(bfsi|banking|banks?|insurance|insurer|fintech|payments?|financial services|lending|wealth|capital markets)\b",
    re.I,
)
SAAS_RE = re.compile(r"\b(saas|enterprise|multi-tenant|b2b)\b", re.I)
MANAGER_RE = re.compile(
    r"people manager|manage (?:a |the |and )?(?:team|engineers)|managing (?:a )?team|"
    r"engineering manager|team lead|direct reports|line manager",
    re.I,
)
CONTRACT_RE = re.compile(r"\bcontract\b|\bc2h\b|contract-to-hire|freelance|\bintern(?:ship)?\b|fixed-term", re.I)
PREFERRED_CITY_RE = re.compile(
    r"\b(kolkata|calcutta|bengaluru|bangalore|hyderabad|pune|chennai|mumbai|navi mumbai|"
    r"gurugram|gurgaon|noida|delhi|new delhi|ncr)\b",
    re.I,
)
_YEARS_RE = re.compile(r"(\d{1,2})\s*\+?\s*(?:-|to|–)?\s*(?:\d{1,2})?\s*\+?\s*years?", re.I)
_STOP = {"the", "and", "of", "for", "a", "an", "to", "in", "with", "at"}


@dataclass
class MatchResult:
    score: float
    dims: dict[str, float]
    reasons: list[str] = field(default_factory=list)
    gaps: list[str] = field(default_factory=list)
    matched: list[str] = field(default_factory=list)


def required_years(text: str) -> Optional[int]:
    """Lowest number of years the posting asks for, e.g. '4-8 years' -> 4, '10+ years' -> 10."""
    nums = [int(m.group(1)) for m in _YEARS_RE.finditer(text or "")]
    nums = [n for n in nums if 0 < n <= 30]
    return min(nums) if nums else None


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", (text or "").lower())) - _STOP


def _title_score(title: str, targets: list[str]) -> tuple[float, str]:
    t = _tokens(title)
    best = 0.0
    for target in targets:
        tt = _tokens(target)
        if t and tt:
            best = max(best, len(t & tt) / len(t | tt))
    if best >= 0.6:
        return 10.0, "close match to one of your target titles"
    if best >= 0.4:
        return 8.0, "partial match to a target title"
    if TITLE_FAMILY_RE.search(title):
        return 7.0, "inside a target role family"
    return 3.0, "title only loosely related to your targets"


def _seniority_score(text: str) -> tuple[float, str]:
    if MANAGER_RE.search(text):
        return 3.0, "management language present (you want IC roles)"
    years = required_years(text)
    if years is None:
        return 7.0, "no explicit experience requirement"
    if years < 4:
        return 8.0, f"asks {years}+ years (below your band)"
    if years <= 8:
        return 10.0, f"asks {years}+ years (inside your 4-8 band)"
    if years <= 10:
        return 6.0, f"asks {years}+ years (above your band)"
    return 2.0, f"asks {years}+ years (well above your band)"


def _location_score(job: Job) -> tuple[float, str]:
    loc = job.location.lower()
    if not loc:
        return 5.0, "location not stated"
    if PREFERRED_CITY_RE.search(loc):
        return 10.0, f"preferred city ({job.location})"
    if REMOTE_RE.search(loc) and INDIA_RE.search(loc):
        return 9.0, "remote, India-eligible"
    if REMOTE_RE.search(loc):
        return 7.0, "remote (India eligibility unclear)"
    if INDIA_RE.search(loc):
        return 6.0, f"India location ({job.location})"
    return 4.0, f"location outside target set ({job.location})"


def _arrangement_score(job: Job) -> tuple[float, str]:
    text = f"{job.title} {job.location}"
    if re.search(r"\bhybrid\b", text, re.I):
        return 8.0, "hybrid"
    if REMOTE_RE.search(text):
        return 10.0, "remote"
    return 6.0, "on-site or not stated"


def score_job(
    job: Job,
    profile: dict[str, Any],
    weights: Optional[dict[str, float]] = None,
    today: Optional[date] = None,  # reserved for future recency weighting
) -> MatchResult:
    w = {**DEFAULT_WEIGHTS, **(weights or {})}
    text = f"{job.title}\n{job.description}\n{job.notes}"
    dims: dict[str, float] = {}
    reasons: list[str] = []
    gaps: list[str] = []

    t_score, t_reason = _title_score(job.title, list(profile.get("target_titles") or []))
    dims["title"] = t_score
    reasons.append(t_reason)

    matched = [name for name, pat in _SKILL_RE.items() if pat.search(text)]
    dims["skills"] = round(10.0 * min(1.0, len(matched) / 6.0), 1)
    if matched:
        reasons.append("stack: " + ", ".join(matched[:6]))

    s_score, s_reason = _seniority_score(text)
    dims["seniority"] = s_score
    reasons.append(s_reason)

    if BFSI_RE.search(text):
        dims["domain"], d_reason = 10.0, "BFSI / fintech domain"
    elif SAAS_RE.search(text):
        dims["domain"], d_reason = 7.0, "enterprise / SaaS domain"
    else:
        dims["domain"], d_reason = 4.0, "domain not clearly BFSI"
    reasons.append(d_reason)

    l_score, l_reason = _location_score(job)
    dims["location"] = l_score
    reasons.append(l_reason)

    a_score, a_reason = _arrangement_score(job)
    dims["arrangement"] = a_score
    reasons.append(a_reason)

    total = sum(w[k] * dims[k] for k in dims) / (sum(w.values()) or 1.0)
    penalty = 0.0
    if CONTRACT_RE.search(f"{job.title} {job.description[:600]}"):
        penalty = 1.5
        reasons.append("contract / intern wording (-1.5)")

    profile_text = " ".join(
        list(profile.get("core_skills") or []) + list(profile.get("notable_projects") or [])
        + list(profile.get("domains") or [])
    )
    for name, pat in _GAP_RE.items():
        if pat.search(text) and not pat.search(profile_text):
            gaps.append(f"JD mentions {name}, not in your profile")
    years = required_years(text)
    if years and years > 8:
        gaps.append(f"asks {years}+ years (your band is 4-8)")

    score = round(max(0.0, min(10.0, total - penalty)), 1)
    return MatchResult(
        score=score,
        dims={k: round(v, 1) for k, v in dims.items()},
        reasons=reasons,
        gaps=gaps,
        matched=matched,
    )
