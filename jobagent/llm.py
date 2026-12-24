"""LLM screen and draft layer. Every LLM step has a deterministic fallback.

- screen_with_llm(): batched JSON scoring of new jobs; retries; missing items fall back.
- llm_kit() / deterministic_kit(): application kit (cover note, bullets, gaps, outreach draft).
Nothing here sends anything. Drafts are text files for the candidate to review and use.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, Callable, Optional

from jobagent.fetch import Job
from jobagent.matcher import MatchResult
from jobagent.providers import Provider

SCREEN_SYSTEM = (
    "You are a strict, honest job-fit screener for ONE candidate. Score each job 0-10 for fit to the "
    "candidate profile. Weigh: target role family (DevOps, DevSecOps, SRE, platform, cloud infrastructure, "
    "release), AWS/Kubernetes/Terraform/CI-CD overlap, 4-8 years experience fit, individual-contributor roles, "
    "BFSI/fintech domain, India location or India-remote eligibility. Penalise GCP-primary roles with no AWS, "
    "US/EU-only remote, and people-management roles. Reply with ONLY a JSON array, one object per job: "
    '{"id": "<id>", "score": <0-10 number>, "reasons": ["short phrase", ...], "gaps": ["short phrase", ...]}. '
    "No prose outside the JSON."
)

DRAFT_SYSTEM = (
    "You write concise, truthful application material for the candidate. Use ONLY facts present in the "
    "profile and job text. Never invent experience or certifications. Output markdown with these sections: "
    "## Cover note (120-150 words), ## Tailored bullets (4 bullets), ## Gaps to address honestly, "
    "## Recruiter outreach note (under 300 characters, for the candidate to send manually). "
    "Do not claim that anything has been applied for or sent."
)


@dataclass
class ScreenResult:
    score: float
    reasons: list[str]
    gaps: list[str]
    method: str  # "deterministic", "llm", or "deterministic-fallback"


def profile_brief(profile: dict[str, Any]) -> dict[str, Any]:
    return {
        "name": profile.get("name", ""),
        "current_title": profile.get("current_title", ""),
        "years_experience": profile.get("years_experience", ""),
        "core_skills": list(profile.get("core_skills") or [])[:20],
        "target_titles": list(profile.get("target_titles") or [])[:15],
        "domains": list(profile.get("domains") or [])[:10],
        "notable_projects": list(profile.get("notable_projects") or [])[:5],
    }


def parse_json_array(text: str) -> list[Any]:
    start, end = text.find("["), text.rfind("]")
    if start == -1 or end <= start:
        raise ValueError("no JSON array in the LLM reply")
    data = json.loads(text[start : end + 1])
    if not isinstance(data, list):
        raise ValueError("expected a JSON array")
    return data


def _str_list(value: Any, limit: int = 4) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(v)[:160] for v in value[:limit]]


def screen_with_llm(
    jobs: list[Job],
    profile: dict[str, Any],
    provider: Provider,
    *,
    batch_size: int = 12,
    retries: int = 1,
    jd_chars: int = 1500,
    fallback: Optional[Callable[[Job], ScreenResult]] = None,
) -> tuple[dict[str, ScreenResult], list[str]]:
    """Score jobs in batches. Returns (results_by_job_id, warnings)."""
    results: dict[str, ScreenResult] = {}
    warnings: list[str] = []
    brief = profile_brief(profile)
    size = max(1, int(batch_size))
    for start in range(0, len(jobs), size):
        batch = jobs[start : start + size]
        payload = [
            {
                "id": j.job_id,
                "title": j.title,
                "company": j.company,
                "location": j.location,
                "jd_excerpt": (j.description or j.notes)[:jd_chars],
            }
            for j in batch
        ]
        user = (
            f"CANDIDATE PROFILE:\n{json.dumps(brief, ensure_ascii=False)}\n\n"
            f"JOBS:\n{json.dumps(payload, ensure_ascii=False)}\n\nReturn only the JSON array."
        )
        parsed: Optional[list[Any]] = None
        for attempt in range(max(0, int(retries)) + 1):
            try:
                reply = provider.complete(SCREEN_SYSTEM, user, max_tokens=160 * len(batch) + 300)
                parsed = parse_json_array(reply)
                break
            except Exception as exc:  # any provider/parse failure -> retry, then fall back
                if attempt == max(0, int(retries)):
                    warnings.append(f"LLM screen batch failed ({type(exc).__name__}); using fallback for {len(batch)} jobs")

        ids = {j.job_id for j in batch}
        for item in parsed or []:
            if not isinstance(item, dict):
                continue
            jid = str(item.get("id", ""))
            if jid not in ids:
                continue
            try:
                score = float(item.get("score", 0))
            except (TypeError, ValueError):
                continue
            results[jid] = ScreenResult(
                score=round(max(0.0, min(10.0, score)), 1),
                reasons=_str_list(item.get("reasons")),
                gaps=_str_list(item.get("gaps")),
                method="llm",
            )
        for job in batch:
            if job.job_id not in results and fallback is not None:
                results[job.job_id] = fallback(job)
    return results, warnings


def pick_projects(profile: dict[str, Any], jd_text: str, n: int = 4) -> list[str]:
    jd_words = set(re.findall(r"[a-z0-9]+", jd_text.lower()))
    projects = list(profile.get("notable_projects") or [])
    ranked = sorted(
        projects,
        key=lambda p: len(set(re.findall(r"[a-z0-9]+", p.lower())) & jd_words),
        reverse=True,
    )
    return ranked[:n]


def deterministic_kit(job: Job, match: MatchResult, profile: dict[str, Any], jd_chars: int = 6000) -> str:
    name = profile.get("name", "Candidate")
    title = profile.get("current_title", "DevOps Engineer")
    years = profile.get("years_experience", "")
    skills = match.matched[:4] or list(profile.get("core_skills") or [])[:4]
    skill_text = ", ".join(skills)
    bullets = pick_projects(profile, (job.description or job.title)[:jd_chars], 4)
    gaps = match.gaps or ["No obvious gaps found by the keyword scorer; verify against the full posting."]
    where = f" in {job.location}" if job.location else ""
    cover = (
        f"Dear {job.company} hiring team,\n\n"
        f"I am a {title} with {years} years of experience in {skill_text}. "
        f"I am interested in the {job.title} role{where}, and I would welcome a conversation about how my "
        "CI/CD, Kubernetes and cloud-operations work could help your team.\n\n"
        f"Best regards,\n{name}"
    )
    outreach = (
        f"Hi, I'm {name}, a {title} with {years} years across AWS, Kubernetes and CI/CD. "
        f"I noticed the {job.title} opening at {job.company} and would value a short chat. Thanks!"
    )[:300]
    lines = [
        f"# {job.title} - {job.company}",
        "",
        f"- Location: {job.location or 'not stated'}",
        f"- Link: {job.url or 'n/a'}",
        f"- Score: {match.score}/10 (deterministic)",
        "",
        "## Why it fits",
        *[f"- {r}" for r in match.reasons],
        "",
        "## Tailored bullets",
        *[f"- {b}" for b in bullets],
        "",
        "## Gaps to address honestly",
        *[f"- {g}" for g in gaps],
        "",
        "## Cover note (edit before use)",
        cover,
        "",
        "## Recruiter outreach note (draft only - you send it yourself)",
        outreach,
        "",
        "> Drafted by jobagent. Nothing has been applied to or sent.",
    ]
    return "\n".join(lines) + "\n"


def llm_kit(
    job: Job,
    match: MatchResult,
    profile: dict[str, Any],
    provider: Optional[Provider],
    jd_chars: int = 6000,
) -> str:
    if provider is None:
        return deterministic_kit(job, match, profile, jd_chars)
    user = (
        f"CANDIDATE PROFILE:\n{json.dumps(profile_brief(profile), ensure_ascii=False)}\n\n"
        f"JOB: {job.title} at {job.company} ({job.location})\nURL: {job.url}\n\n"
        f"JOB DESCRIPTION:\n{(job.description or job.notes)[:jd_chars]}\n"
    )
    try:
        text = provider.complete(DRAFT_SYSTEM, user, max_tokens=1500).strip()
    except Exception:
        return deterministic_kit(job, match, profile, jd_chars)
    if not text:
        return deterministic_kit(job, match, profile, jd_chars)
    return f"# {job.title} - {job.company}\n\n- Location: {job.location or 'not stated'}\n- Link: {job.url or 'n/a'}\n\n{text}\n\n> Drafted by jobagent (LLM). Nothing has been applied to or sent.\n"
