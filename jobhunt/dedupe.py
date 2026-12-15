"""Cross-source dedupe: the same role found on Greenhouse AND LinkedIn is one job.

The store dedupes across runs by job_id, but a browser-found copy gets a
different id (`browser:linkedin:J003`) from its ATS copy
(`greenhouse:groww:123`), so without this step a broad run emails the same
opening twice. Merge key, strongest first:

  1. canonical URL (tracking query params stripped), or
  2. company + requisition id, or
  3. company + normalised title + normalised location, when the descriptions
     also overlap (distinct requisitions at one company must not merge).

On a merge the survivor keeps the longest description, prefers an official
(employer/ATS) URL over a board URL, and accumulates every source URL and
board name so the report can show where the role was seen.
"""
from __future__ import annotations

import re
import urllib.parse

from .fetch import Job

_TRACKING = {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
             "gclid", "fbclid", "ref", "referral", "source", "trk", "currentjobid"}
_OFFICIAL_ATS = ("greenhouse", "lever", "ashby")


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()


def canonical_url(url: str) -> str:
    """Lowercased host+path with tracking params/fragment/trailing slash gone."""
    if not url:
        return ""
    parts = urllib.parse.urlsplit(url.strip())
    if not parts.netloc:
        return url.strip().lower().rstrip("/")
    query = [(k, v) for k, v in urllib.parse.parse_qsl(parts.query)
             if k.lower() not in _TRACKING]
    return urllib.parse.urlunsplit((
        parts.scheme.lower(), parts.netloc.lower(), parts.path.rstrip("/"),
        urllib.parse.urlencode(query), ""))


def _tokens(text: str) -> set[str]:
    return {w for w in _norm(text).split() if len(w) > 2}


def _similar(a: Job, b: Job) -> bool:
    """Description overlap guards the company+title+location key: two distinct
    requisitions share a title all the time, but not a JD.

    Empty description on either side means NO merge on this key (return
    False). Two-phase fetching lists Greenhouse/SmartRecruiters jobs
    without JD bodies, so "no evidence to contradict" would merge every
    distinct requisition that shares a title+location — at 7,700 fetched
    postings that collapsed ~1,400 distinct roles. URL/requisition merges
    (hard keys) are unaffected, and cli.py re-runs dedupe after JD
    hydration, when the guard can do its job again."""
    ta, tb = _tokens(a.description), _tokens(b.description)
    if not ta or not tb:
        return False
    return len(ta & tb) / max(len(ta | tb), 1) >= 0.5


def _is_official(job: Job) -> bool:
    if job.ats.split(":")[0] in _OFFICIAL_ATS:
        return True
    return bool(job.official_url) and canonical_url(job.official_url) == canonical_url(job.url)


def _merge_into(dst: Job, src: Job) -> Job:
    if len(src.description or "") > len(dst.description or ""):
        dst.description = src.description
    if _is_official(src) and not _is_official(dst):
        dst.url, dst.official_url, dst.ats = src.url, src.official_url or src.url, src.ats
        dst.job_id = src.job_id  # official id wins: future ATS runs dedupe on it
    for field_name in ("employment_type", "requisition_id", "remote_eligibility",
                       "required_skills", "preferred_skills", "salary", "posted_at"):
        if not getattr(dst, field_name) and getattr(src, field_name):
            setattr(dst, field_name, getattr(src, field_name))
    if src.listing_status != "Unverified" and dst.listing_status == "Unverified":
        dst.listing_status = src.listing_status
    if (src.score or 0) > (dst.score or 0):
        dst.score, dst.score_breakdown = src.score, src.score_breakdown
        dst.reason = src.reason or dst.reason
    dst.source_urls = list(dict.fromkeys(
        dst.source_urls + src.source_urls + [dst.url, src.url,
                                             dst.official_url, src.official_url]))
    dst.source_urls = [u for u in dst.source_urls if u]
    dst.sources = list(dict.fromkeys(dst.sources + src.sources))
    return dst


def dedupe(jobs: list[Job]) -> tuple[list[Job], int]:
    """Merge duplicates within one run. Returns (unique_jobs, removed_count).

    Indexed buckets instead of a pairwise scan: the old O(n^2) loop called
    canonical_url() + three _norm() regexes for every pair, which over
    ~7,700 fetched postings is ~30M pairs — the run spent most of its wall
    clock there, not fetching. Semantics are unchanged: same merge keys in
    the same priority order, first kept job wins.
    """
    out: list[Job] = []
    removed = 0
    by_url: dict[str, Job] = {}
    by_req: dict[tuple[str, str], Job] = {}
    by_title: dict[tuple[str, str, str], list[Job]] = {}

    def _index(kept: Job) -> None:
        cu = canonical_url(kept.url)
        if cu:
            by_url.setdefault(cu, kept)
        if kept.requisition_id:
            by_req.setdefault((_norm(kept.company), kept.requisition_id), kept)
        key = (_norm(kept.company), _norm(kept.title), _norm(kept.location))
        by_title.setdefault(key, []).append(kept)

    for job in jobs:
        job.source_urls = list(dict.fromkeys(job.source_urls + ([job.url] if job.url else [])))
        if not job.sources and job.ats:
            job.sources = [job.ats]
        hit = None
        cu = canonical_url(job.url)
        if cu and cu in by_url:
            hit = by_url[cu]
        if hit is None and job.requisition_id:
            hit = by_req.get((_norm(job.company), job.requisition_id))
        if hit is None:
            key = (_norm(job.company), _norm(job.title), _norm(job.location))
            for kept in by_title.get(key, []):
                if _similar(job, kept):
                    hit = kept
                    break
        if hit is None:
            out.append(job)
            _index(job)
        else:
            _merge_into(hit, job)
            removed += 1
            # A merge can promote the source's official URL onto the survivor;
            # index it so later copies of that URL still find this job.
            _index(hit)
    return out, removed
