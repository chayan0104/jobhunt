"""Free, deterministic pre-filter: title, location, age, GCP-only and remote-eligibility.

Runs before any scoring or LLM call, so it costs nothing. Rules come from config.yaml [filters].
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import Any

from jobagent.fetch import Job

REMOTE_RE = re.compile(r"\bremote\b|work from home|\bwfh\b|\banywhere\b", re.I)
INDIA_RE = re.compile(r"\bindia\b", re.I)
# Locations that restrict a "remote" role to another country (checked on the location field only).
FOREIGN_RE = re.compile(
    r"\b(usa|u\.s\.a?|us only|united states|canada|united kingdom|uk|emea|europe|eu|germany|"
    r"netherlands|ireland|poland|spain|france|australia|singapore|philippines|mexico|brazil|"
    r"latam|japan|china|uae|dubai|saudi arabia|new zealand|israel|us)\b",
    re.I,
)
GCP_RE = re.compile(r"\bgcp\b|google cloud|\bgke\b|bigquery|cloud run|vertex ai", re.I)
AWS_RE = re.compile(r"\baws\b|amazon web services|\beks\b|\bec2\b|cloudformation", re.I)
_YEARS_RE = re.compile(r"(\d{1,2})\s*\+?\s*(?:-|to|–)?\s*(?:\d{1,2})?\s*\+?\s*years?", re.I)


def required_years(text: str) -> int | None:
    """Return the lowest experience requirement in text."""
    nums = [int(match.group(1)) for match in _YEARS_RE.finditer(text or "")]
    nums = [n for n in nums if 0 < n <= 30]
    return min(nums) if nums else None


@dataclass(frozen=True)
class Verdict:
    keep: bool
    reason: str
    needs_review: bool = False


class Prefilter:
    def __init__(
        self,
        filters: dict[str, Any],
        today: date,
        candidate_years: int | None = None,
    ):
        self.today = today
        self.include = [re.compile(p, re.I) for p in filters.get("include_titles", []) or []]
        self.exclude = [re.compile(p, re.I) for p in filters.get("exclude_titles", []) or []]
        self.location_terms = [
            re.compile(r"\b" + re.escape(str(t).lower()) + r"\b", re.I)
            for t in filters.get("locations", []) or []
        ]
        self.allow_remote = bool(filters.get("allow_remote", True))
        self.max_age_days = int(filters.get("max_age_days", 2))
        self.exclude_gcp = bool(filters.get("exclude_gcp_without_aws", True))
        self.candidate_years = candidate_years

    def check(self, job: Job) -> Verdict:
        title = job.title
        if not title:
            return Verdict(False, "no title")

        if not any(p.search(title) for p in self.include):
            return Verdict(False, "title: no target family match")
        for pattern in self.exclude:
            match = pattern.search(title)
            if match:
                return Verdict(False, f"title: excluded term '{match.group(0)}'")

        needs_review = False
        loc_text = f"{job.location} {title}".lower()
        loc_ok = any(p.search(loc_text) for p in self.location_terms)
        if not loc_ok:
            if self.allow_remote and REMOTE_RE.search(f"{job.location} {title}"):
                if FOREIGN_RE.search(job.location) and not INDIA_RE.search(job.location):
                    return Verdict(False, f"location: remote but restricted to another country ({job.location})")
                loc_ok = True
            elif not job.location.strip():
                loc_ok, needs_review = True, True  # unknown location: keep for review
        if not loc_ok:
            return Verdict(False, f"location: '{job.location}' is not in the target list")

        if job.posted is None:
            needs_review = True  # undated listings stay as "Needs review"
        else:
            age = (self.today - job.posted).days
            if age > self.max_age_days:
                return Verdict(False, f"stale: posted {age} days ago (window {self.max_age_days})")

        if self.candidate_years is not None:
            years = required_years(f"{job.title} {job.description}")
            if years is not None and years > self.candidate_years:
                return Verdict(
                    False,
                    f"experience: asks {years}+ years (candidate has {self.candidate_years})",
                )

        if self.exclude_gcp:
            text = f"{title} {job.description}"
            if GCP_RE.search(text) and not AWS_RE.search(text):
                return Verdict(False, "GCP-primary role (GCP named, AWS not mentioned)")

        return Verdict(True, "ok", needs_review)


def apply_prefilter(
    jobs: list[Job],
    filters: dict[str, Any],
    today: date,
    candidate_years: int | None = None,
) -> tuple[list[Job], list[tuple[Job, str]]]:
    checker = Prefilter(filters, today, candidate_years=candidate_years)
    kept: list[Job] = []
    rejected: list[tuple[Job, str]] = []
    for job in jobs:
        verdict = checker.check(job)
        if verdict.keep:
            job.needs_review = job.needs_review or verdict.needs_review
            kept.append(job)
        else:
            rejected.append((job, verdict.reason))
    return kept, rejected
