"""Cross-source de-duplication.

A job is a duplicate of an earlier one when any of these hold:
  1. same normalised URL,
  2. same company + same requisition / job id,
  3. same company + title + compatible location + description overlap (Jaccard >= 0.6),
     or the same company + title + location when one side has no description.
ATS records are preferred over browser-research rows, and richer descriptions win ties.
"""

from __future__ import annotations

import re
from typing import Iterable

from jobagent.fetch import Job

_TOKEN_RE = re.compile(r"[a-z0-9]+")
_REQ_RE = re.compile(r"\breq(?:uisition)?\s*(?:id)?\s*[:#-]?\s*([A-Z]{0,4}[-_]?\d{3,})", re.I)
SHINGLE_SIZE = 4
MAX_TOKENS = 400
DESCRIPTION_THRESHOLD = 0.6


def norm_text(text: str | None) -> str:
    return " ".join(_TOKEN_RE.findall((text or "").lower()))


def company_key(job: Job) -> str:
    return norm_text(job.company)


def title_key(job: Job) -> str:
    return norm_text(job.title)


def requisition_key(job: Job) -> str:
    if job.requisition:
        return norm_text(job.requisition)
    match = _REQ_RE.search(f"{job.title} {job.description[:2000]}")
    return norm_text(match.group(1)) if match else ""


def shingles(text: str) -> set[str]:
    tokens = norm_text(text).split()[:MAX_TOKENS]
    if not tokens:
        return set()
    if len(tokens) <= SHINGLE_SIZE:
        return {" ".join(tokens)}
    return {" ".join(tokens[i : i + SHINGLE_SIZE]) for i in range(len(tokens) - SHINGLE_SIZE + 1)}


def jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _locations_compatible(a: Job, b: Job) -> bool:
    la, lb = set(norm_text(a.location).split()), set(norm_text(b.location).split())
    if not la or not lb:
        return True
    return bool(la & lb)


def duplicate_reason(a: Job, b: Job) -> str | None:
    """Return a human-readable reason if a and b describe the same listing."""
    if a.url_key and a.url_key == b.url_key:
        return "same URL"
    ca, cb = company_key(a), company_key(b)
    if not ca or ca != cb:
        return None
    ra, rb = requisition_key(a), requisition_key(b)
    if ra and ra == rb:
        return "same requisition"
    if title_key(a) != title_key(b) or not _locations_compatible(a, b):
        return None
    if not a.description or not b.description:
        return "same company, title and location"
    if jaccard(shingles(a.description), shingles(b.description)) >= DESCRIPTION_THRESHOLD:
        return "description overlap"
    return None


def dedupe(jobs: Iterable[Job]) -> tuple[list[Job], list[tuple[Job, Job, str]]]:
    """Return (kept, dropped) where dropped items are (kept_match, dropped_job, reason)."""
    ordered = sorted(jobs, key=lambda j: (0 if j.is_ats else 1, -len(j.description or "")))
    kept: list[Job] = []
    dropped: list[tuple[Job, Job, str]] = []
    by_url: dict[str, Job] = {}
    by_req: dict[tuple[str, str], Job] = {}
    buckets: dict[tuple[str, str], list[Job]] = {}

    for job in ordered:
        bucket_key = (company_key(job), title_key(job))
        match: Job | None = None
        reason: str | None = None
        if job.url_key and job.url_key in by_url:
            match, reason = by_url[job.url_key], "same URL"
        else:
            rk = requisition_key(job)
            if rk and (company_key(job), rk) in by_req:
                match, reason = by_req[(company_key(job), rk)], "same requisition"
            else:
                for candidate in buckets.get(bucket_key, []):
                    reason = duplicate_reason(candidate, job)
                    if reason:
                        match = candidate
                        break
        if match is not None:
            dropped.append((match, job, reason or "duplicate"))
            continue

        kept.append(job)
        if job.url_key:
            by_url[job.url_key] = job
        rk = requisition_key(job)
        if rk and company_key(job):
            by_req[(company_key(job), rk)] = job
        buckets.setdefault(bucket_key, []).append(job)
    return kept, dropped
