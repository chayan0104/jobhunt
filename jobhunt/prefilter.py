"""Deterministic filter that runs BEFORE any LLM call.

This is the whole cost story: ~2000 raw jobs -> ~40 candidates for ~0 rupees,
so Claude only ever reads jobs that already passed title + location + freshness.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

from .fetch import Job

REMOTE_HINTS = ("remote", "anywhere", "work from home", "wfh", "distributed")

# AWS-first gate (preferences.md: GCP-primary roles are a hard dealbreaker).
# A role is dropped only when it names GCP/Google Cloud (or GKE, which implies
# GCP) and never mentions AWS — cloud-agnostic DevOps roles and AWS+GCP
# multi-cloud roles survive. EKS counts as AWS even when "AWS" is unwritten.
_GCP_RE = re.compile(r"\bgcp\b|google cloud|\bgke\b", re.I)
_AWS_RE = re.compile(r"\baws\b|amazon web services|\beks\b", re.I)


def is_gcp_only(job: Job) -> bool:
    """True when the listing is GCP-primary with no AWS component."""
    text = " ".join(part for part in (
        job.title, job.description, job.required_skills, job.preferred_skills)
        if part)
    return bool(_GCP_RE.search(text)) and not _AWS_RE.search(text)


def _any_match(patterns: list[str], text: str) -> bool:
    return any(re.search(p, text, re.I) for p in patterns)


def india_remote_hint(job: Job, locs: list[str]) -> bool:
    """True when the JD itself evidences India hiring for a remote/hybrid role.

    Many ATS listings carry a bare "Remote" (or a HQ city) in the location
    field while the JD says "remote, India-based team" / "candidates hired
    in India". The location gate used to drop those before the LLM ever
    saw them; proximity patterns (a target location within ~120 chars of
    remote/hybrid/hiring language) rescue them without letting boilerplate
    office lists ("offices in Bangalore, London, NYC") through.
    """
    text = " ".join(p for p in (job.location, job.remote_eligibility,
                               (job.description or "")[:8000]) if p).lower()
    if not text:
        return False
    for loc in locs:
        if not loc:
            continue
        pat = re.escape(loc)
        if re.search(rf"{pat}[^.]{{0,120}}(remote|hybrid|hiring|hired|based)", text):
            return True
        if re.search(rf"(remote|hybrid|hiring|based)[^.]{{0,120}}{pat}", text):
            return True
    return False


def _parse_date(value: str | None) -> datetime | None:
    if not value:
        return None
    v = value.replace("Z", "+00:00")
    for fmt in (None, "%Y-%m-%d", "%Y-%m-%dT%H:%M:%S"):
        try:
            dt = datetime.fromisoformat(v) if fmt is None else datetime.strptime(v, fmt)
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def prefilter(jobs: list[Job], cfg: dict) -> list[Job]:
    inc = cfg.get("include_titles") or [r"."]
    exc = cfg.get("exclude_titles") or []
    locs = [l.lower() for l in (cfg.get("locations") or [])]
    allow_remote = bool(cfg.get("allow_remote", True))
    max_age = cfg.get("max_age_days")
    cutoff = datetime.now(timezone.utc) - timedelta(days=max_age) if max_age else None
    exclude_gcp_only = bool(cfg.get("exclude_gcp_without_aws", False))

    kept, stats = [], {"title": 0, "location": 0, "age": 0, "cloud": 0}
    for j in jobs:
        if not _any_match(inc, j.title) or (exc and _any_match(exc, j.title)):
            stats["title"] += 1
            continue

        if exclude_gcp_only and is_gcp_only(j):
            stats["cloud"] += 1
            continue

        if locs:
            hay = f"{j.location} {j.title}".lower()
            is_remote = allow_remote and any(h in hay for h in REMOTE_HINTS)
            if not is_remote and not any(l in hay for l in locs) \
                    and not india_remote_hint(j, locs):
                stats["location"] += 1
                continue

        if cutoff:
            posted = _parse_date(j.posted_at)
            if posted and posted < cutoff:
                stats["age"] += 1
                continue

        kept.append(j)

    print(f"  prefilter: {len(jobs)} -> {len(kept)} "
          f"(dropped title={stats['title']} location={stats['location']} "
          f"stale={stats['age']} gcp-only={stats['cloud']})")
    return kept


def review_reasons(job: Job, cfg: dict) -> list[str]:
    """Why a surviving job is "Needs review" instead of "Shortlist".

    Missing evidence is not a confirmed mismatch (preferences.md): an undated
    posting, or a remote role whose hiring country is unstated, stays in the
    results but must be verified by a human before drafting/applying. An empty
    list means every hard constraint is supported by the listing itself.
    """
    reasons: list[str] = []
    locs = [l.lower() for l in (cfg.get("locations") or [])]

    if not _parse_date(job.posted_at):
        reasons.append("Posting date not stated — age unverified (last-14-days rule)")

    hay = f"{job.location} {job.remote_eligibility or ''}".lower()
    is_remote = any(h in hay for h in REMOTE_HINTS)
    if is_remote and locs and not any(l in hay for l in locs) \
            and not india_remote_hint(job, locs):
        reasons.append(
            f"Remote but hiring country unstated (location: {job.location or 'not stated'}) "
            "— verify India eligibility")
    elif not job.location:
        reasons.append("Location not stated — verify it is an accepted city / India-remote")

    if job.listing_status == "Unverified" and job.ats.startswith("browser:"):
        reasons.append("Listing not verified open on the board — re-open before applying")

    return reasons
