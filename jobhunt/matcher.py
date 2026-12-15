"""Deterministic profile matcher: free, offline, no tokens.

Two jobs in the pipeline:

  1. Pre-ranking before the candidate cap (cli.py). Prefilter can pass more
     jobs than the LLM budget allows; truncating in board order would send
     the budget to whichever board happened to be listed first. Ranking by
     this score first means the cap keeps the best fits.
  2. Screen fallback (llm.py). When a screening batch fails (empty reply
     from a reasoning model, a 502 from a free gateway, ...), the batch is
     scored here instead of being dropped — a provider outage must never
     again produce an empty digest (see logs/run-2026-12-14-providerfix2.log,
     where all 10 batches failed and 76 candidates produced 0 matches).

It is NOT a replacement for the LLM screen: it cannot read nuance, but it
boxes the same 5-dimension 0-10 rubric (llm.RUBRIC_MAX) from evidence that
is mechanically checkable — skill lexicon hits against the profile, title
seniority words, required-years extraction, and location evidence.
"""
from __future__ import annotations

import re
from typing import Any

from .fetch import Job

# Skill groups: (canonical label, JD regex, needles that must appear in the
# profile's skill blob for the group to count as evidenced, weight).
# Synonyms matter: Indian JDs say "K8s", "CICD", "IAC" — a literal profile
# substring match misses all of them.
SKILL_GROUPS: list[tuple[str, str, list[str], float]] = [
    ("AWS", r"\baws\b|amazon web services|\beks\b|\bec2\b|\bs3\b|\biam\b|\bvpc\b",
     ["aws"], 3.0),
    ("Kubernetes", r"kubernetes|\bk8s\b|\beks\b|\bake\b|\bgke\b",
     ["kubernetes", "eks"], 3.0),
    ("CI/CD", r"ci/cd|ci-cd|cicd|continuous integration|continuous delivery|continuous deployment",
     ["ci/cd", "ci-cd", "cicd"], 3.0),
    ("Terraform/IaC", r"terraform|\biac\b|infrastructure as code|pulumi|cloudformation",
     ["terraform", "infrastructure as code", "iac"], 2.0),
    ("Docker", r"docker|containeri[sz]ation|\becr\b",
     ["docker"], 2.0),
    ("Jenkins", r"jenkins",
     ["jenkins"], 2.0),
    ("DevSecOps scanning", r"devsecops|sast|dast|\bsca\b|sonarqube|checkmarx|fortify|black ?duck|trivy|checkov|owasp|security scanning|vulnerability scanning",
     ["devsecops", "sast", "sonarqube", "trivy", "checkov"], 2.0),
    ("Linux/RHEL", r"\blinux\b|rhel|unix shell|bash scripting",
     ["linux", "rhel"], 2.0),
    ("Helm", r"\bhelm\b",
     ["helm"], 1.0),
    ("Observability", r"prometheus|grafana|dynatrace|cloudwatch|datadog|new relic|observability|monitoring",
     ["prometheus", "grafana", "dynatrace", "cloudwatch"], 1.5),
    ("Bash/Python scripting", r"\bbash\b|\bpython\b|shell scripting|automation scripts?",
     ["bash", "python"], 1.0),
    ("Release/production support", r"release management|production support|on-call|on call|incident management|root cause|rca\b|rollback|blue-green|canary",
     ["release management", "production support", "incident"], 1.5),
]

# Technologies the JD may require that this profile does NOT evidence.
# Presence in the JD is a gap, never points (mirrors SCREEN_SYSTEM).
GAP_SIGNALS: list[tuple[str, str]] = [
    ("Ansible", r"ansible"),
    ("Argo CD / GitOps", r"argocd|argo cd|fluxcd|flux cd|gitops"),
    ("GitHub Actions", r"github actions"),
    ("GitLab CI", r"gitlab ci"),
    ("GCP", r"\bgcp\b|google cloud|\bgke\b"),
    ("Go", r"\bgolang\b|\bgo programming\b"),
    ("ServiceNow", r"servicenow"),
    ("Kafka", r"\bkafka\b"),
]

_TARGET_LOCATIONS = ("kolkata", "bangalore", "bengaluru", "hyderabad", "pune",
                     "chennai", "mumbai", "gurugram", "gurgaon", "noida",
                     "delhi", "india")
_BFSI_RE = re.compile(
    r"\bbfsi\b|banking|fintech|financial services|insurance|payments", re.I)
_STAFF_RE = re.compile(r"\b(staff|principal|distinguished|fellow|director|chief|vp|head of)\b", re.I)
_MANAGER_RE = re.compile(r"\b(manager|management|team lead|tech lead|lead)\b", re.I)
_JUNIOR_RE = re.compile(r"\b(intern|junior|associate|trainee|entry)\b", re.I)
_SENIOR_RE = re.compile(r"\b(senior|sr\.?|lead)\b", re.I)
_YEARS_RE = re.compile(r"(\d{1,2})\s*\+?\s*(?:-|to|–|—)\s*\d{1,2}\s*(?:years|yrs)", re.I)
_YEARS_PLUS_RE = re.compile(r"(\d{1,2})\s*\+?\s*(?:years|yrs)", re.I)


def _profile_blob(profile: dict) -> str:
    parts = list(profile.get("core_skills") or [])
    parts += list(profile.get("domains") or [])
    parts += list(profile.get("notable_projects") or [])
    if profile.get("education"):
        parts.append(str(profile["education"]))
    return " ".join(str(p) for p in parts).lower()


def _required_years(text: str) -> int | None:
    """Lowest years figure in a range ("4-6 years" -> 4) or a bare "5+ years"."""
    m = _YEARS_RE.search(text)
    if m:
        return int(m.group(1))
    m = _YEARS_PLUS_RE.search(text)
    return int(m.group(1)) if m else None


def score_job(job: Job, profile: dict) -> tuple[dict[str, float], str, str, list[str]]:
    """Return (breakdown, reason, gaps, matched_labels) on the 0-10 rubric."""
    blob = _profile_blob(profile)
    text = " ".join(p for p in (job.title, job.description, job.required_skills,
                                job.preferred_skills) if p)
    low = text.lower()

    matched: list[str] = []
    earned = total = 0.0
    for label, pattern, needles, weight in SKILL_GROUPS:
        if not any(n in blob for n in needles):
            continue  # not evidenced by the profile: no points either way
        total += weight
        if re.search(pattern, low):
            earned += weight
            matched.append(label)
    core = round(4.0 * earned / total, 1) if total else 0.0

    # --- relevant experience: core overlap + regulated-domain match --------
    frac = earned / total if total else 0.0
    exp = round(min(2.0, frac * 1.5 + (0.5 if _BFSI_RE.search(low) else 0.0)), 1)

    # --- seniority & scope --------------------------------------------------
    title = job.title or ""
    cand_years = float(profile.get("years_experience") or 5)
    req_years = _required_years(low)
    if _STAFF_RE.search(title) or req_years is not None and req_years >= 10:
        seniority = 0.0
    elif _JUNIOR_RE.search(title):
        seniority = 0.5
    elif _MANAGER_RE.search(title) and not _SENIOR_RE.search(title):
        seniority = 0.5
    elif req_years is not None and req_years > cand_years + 3:
        seniority = 1.0
    elif _SENIOR_RE.search(title):
        seniority = 1.5
    else:
        seniority = 2.0 if req_years is None or req_years <= cand_years + 1 else 1.5

    # --- practical fit --------------------------------------------------------
    loc = (job.location or "").lower()
    hay = f"{loc} {job.remote_eligibility or ''}".lower()
    if any(c in hay for c in _TARGET_LOCATIONS):
        practical = 1.0
    elif "remote" in hay or "anywhere" in hay or "distributed" in hay:
        # Generic remote: India eligibility must be evidenced in the JD text.
        practical = 0.9 if re.search(
            r"india", low) and re.search(r"remote|based|hire|hiring|eligib", low) else 0.4
    elif any(c in loc for c in ("apac", "asia")):
        practical = 0.4
    else:
        practical = 0.0

    # --- preferred ------------------------------------------------------------
    preferred = 0.0
    if _BFSI_RE.search(low):
        preferred += 0.5
    if re.search(r"\baws certified|solutions architect", low):
        preferred += 0.5
    preferred = round(min(1.0, preferred), 1)

    breakdown = {
        "core_skills": core,
        "relevant_experience": exp,
        "seniority_scope": round(seniority, 1),
        "practical_fit": round(practical, 1),
        "preferred": preferred,
    }

    gaps = [label for label, pattern in GAP_SIGNALS if re.search(pattern, low)]
    if req_years is not None and req_years > cand_years + 2:
        gaps.append(f"requires {req_years}+ years (profile: {cand_years:g})")
    reason = ("[deterministic] matched: " + ", ".join(matched[:6])) if matched \
        else "[deterministic] no evidenced skill overlap"
    return breakdown, reason, "; ".join(gaps[:4]), matched


def relevance(job: Job, profile: dict) -> float:
    """Rubric total for ordering (pre-cap ranking). Does not mutate the job."""
    breakdown, _reason, _gaps, _matched = score_job(job, profile)
    return max(1.0, round(sum(breakdown.values()), 1))


def rank_jobs(jobs: list[Job], profile: dict) -> list[Job]:
    """Best deterministic fits first; fresher postings win ties."""
    by_freshness = sorted(jobs, key=lambda j: j.posted_at or "", reverse=True)
    return sorted(by_freshness, key=lambda j: -relevance(j, profile))


def deterministic_screen(jobs: list[Job], profile: dict, **_) -> list[Job]:
    """Score jobs in place on the llm rubric (fallback + offline scorer)."""
    for j in jobs:
        breakdown, reason, gaps, _matched = score_job(j, profile)
        j.score_breakdown = breakdown
        j.score = max(1.0, round(sum(breakdown.values()), 1))
        j.reason = reason
        if gaps and not j.gaps:
            j.gaps = gaps
    return jobs
