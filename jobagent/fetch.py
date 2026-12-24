"""ATS adapters (Greenhouse, Lever, Ashby, SmartRecruiters) and the shared Job model.

All four are public, keyless job-board APIs. Nothing here logs in or submits anything.
"""

from __future__ import annotations

import hashlib
import html
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Optional
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import requests
import yaml

USER_AGENT = "Mozilla/5.0 (compatible; jobagent/1.0; personal job search)"
TIMEOUT = 20
ATS_SOURCES = ("greenhouse", "lever", "ashby", "smartrecruiters")
SMARTRECRUITERS_MAX = 1000
TRACKING_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "ref", "source", "gh_src", "trk", "trackingid", "fbclid", "gclid",
}

_TAG_RE = re.compile(r"<[^>]+>")
_BLOCK_RE = re.compile(r"(?i)<\s*(br|/p|/li|/div|/h\d|/tr)\s*/?>")
_SPACE_RE = re.compile(r"[ \t\f\v]+")


@dataclass
class Job:
    """One job listing, from any source (ATS API or browser research)."""

    title: str
    company: str
    location: str = ""
    url: str = ""
    source: str = "unknown"
    posted: Optional[date] = None
    description: str = ""
    requisition: str = ""
    notes: str = ""
    needs_review: bool = False
    job_id: str = ""

    def __post_init__(self) -> None:
        self.title = (self.title or "").strip()
        self.company = (self.company or "").strip()
        self.location = (self.location or "").strip()
        self.url = (self.url or "").strip()
        self.description = self.description or ""
        if not self.job_id:
            self.job_id = make_job_id(self)

    @property
    def is_ats(self) -> bool:
        return self.source.split(":", 1)[0] in ATS_SOURCES

    @property
    def url_key(self) -> str:
        return normalize_url(self.url)

    def age_days(self, today: date) -> Optional[int]:
        return None if self.posted is None else (today - self.posted).days


def make_job_id(job: Job) -> str:
    key = normalize_url(job.url) or f"{job.company}|{job.title}|{job.location}".lower()
    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:12]


def normalize_url(url: str) -> str:
    """Lower-case host, drop 'www.', tracking params and trailing slashes."""
    if not url:
        return ""
    try:
        parts = urlsplit(url.strip())
    except ValueError:
        return url.strip().lower()
    drop = {t.lower() for t in TRACKING_PARAMS}
    query = [(k, v) for k, v in parse_qsl(parts.query) if k.lower() not in drop]
    host = parts.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    return urlunsplit(
        (parts.scheme.lower() or "https", host, parts.path.rstrip("/"), urlencode(sorted(query)), "")
    )


def strip_html(text: Any) -> str:
    if not text:
        return ""
    text = html.unescape(str(text))
    text = _BLOCK_RE.sub("\n", text)
    text = _TAG_RE.sub(" ", text)
    text = html.unescape(text)
    lines = [_SPACE_RE.sub(" ", ln).strip() for ln in text.splitlines()]
    return "\n".join(ln for ln in lines if ln)


def coerce_date(value: Any) -> Optional[date]:
    """Accept dates, datetimes, epoch seconds/milliseconds and common string formats."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc).date() if value.tzinfo else value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, (int, float)):
        seconds = value / 1000 if value > 1e11 else value
        return datetime.fromtimestamp(seconds, tz=timezone.utc).date()
    text = str(value).strip()
    if not text:
        return None
    try:
        return coerce_date(datetime.fromisoformat(text.replace("Z", "+00:00")))
    except ValueError:
        pass
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d %b %Y", "%b %d, %Y", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def get_json(url: str, params: Optional[dict] = None) -> Any:
    resp = requests.get(
        url,
        params=params,
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
        timeout=TIMEOUT,
    )
    resp.raise_for_status()
    return resp.json()


# --- Greenhouse -----------------------------------------------------------
def parse_greenhouse(payload: Any, company: str, slug: str) -> list[Job]:
    jobs: list[Job] = []
    for item in (payload or {}).get("jobs", []) or []:
        loc = (item.get("location") or {}).get("name", "")
        jobs.append(
            Job(
                title=item.get("title", ""),
                company=company,
                location=loc,
                url=item.get("absolute_url", ""),
                source=f"greenhouse:{slug}",
                posted=coerce_date(item.get("first_published") or item.get("updated_at")),
                description=strip_html(item.get("content")),
                requisition=str(item.get("requisition_id") or item.get("id") or ""),
            )
        )
    return jobs


# --- Lever ----------------------------------------------------------------
def parse_lever(payload: Any, company: str, slug: str) -> list[Job]:
    jobs: list[Job] = []
    for item in payload or []:
        cats = item.get("categories") or {}
        parts = [item.get("descriptionPlain") or strip_html(item.get("description"))]
        for block in item.get("lists") or []:
            parts.append(block.get("text", ""))
            parts.append(strip_html(block.get("content")))
        parts.append(item.get("additionalPlain") or strip_html(item.get("additional")))
        locations = [cats.get("location") or ""] + list(cats.get("allLocations") or [])
        location = "; ".join(dict.fromkeys(loc for loc in locations if loc))
        jobs.append(
            Job(
                title=item.get("text", ""),
                company=company,
                location=location,
                url=item.get("hostedUrl") or item.get("applyUrl") or "",
                source=f"lever:{slug}",
                posted=coerce_date(item.get("createdAt")),
                description="\n".join(p for p in parts if p),
                requisition=str(item.get("id", "")),
            )
        )
    return jobs


# --- Ashby ----------------------------------------------------------------
def parse_ashby(payload: Any, company: str, slug: str) -> list[Job]:
    jobs: list[Job] = []
    for item in (payload or {}).get("jobs", []) or []:
        if item.get("isListed") is False:
            continue
        loc_parts = [item.get("location") or ""]
        loc_parts += [s.get("location", "") for s in item.get("secondaryLocations") or []]
        location = "; ".join(dict.fromkeys(p for p in loc_parts if p))
        if item.get("isRemote") and "remote" not in location.lower():
            location = f"{location}; Remote".strip("; ")
        jobs.append(
            Job(
                title=item.get("title", ""),
                company=company,
                location=location,
                url=item.get("jobUrl") or item.get("applyUrl") or "",
                source=f"ashby:{slug}",
                posted=coerce_date(item.get("publishedAt")),
                description=item.get("descriptionPlain") or strip_html(item.get("descriptionHtml")),
                requisition=str(item.get("id", "")),
            )
        )
    return jobs


# --- SmartRecruiters ------------------------------------------------------
def parse_smartrecruiters_list(payload: Any, company: str, slug: str) -> list[Job]:
    jobs: list[Job] = []
    for item in (payload or {}).get("content", []) or []:
        loc = item.get("location") or {}
        location = loc.get("fullLocation") or ", ".join(
            p for p in (loc.get("city"), loc.get("region"), loc.get("country")) if p
        )
        if loc.get("remote") and "remote" not in location.lower():
            location = f"{location} (Remote)".strip()
        posting_id = str(item.get("id", ""))
        jobs.append(
            Job(
                title=item.get("name", ""),
                company=company,
                location=location,
                url=f"https://jobs.smartrecruiters.com/{slug}/{posting_id}",
                source=f"smartrecruiters:{slug}",
                posted=coerce_date(item.get("releasedDate")),
                requisition=posting_id,
            )
        )
    return jobs


def parse_smartrecruiters_detail(detail: Any) -> str:
    sections = ((detail or {}).get("jobAd") or {}).get("sections") or {}
    parts = [strip_html(sec.get("text", "")) for sec in sections.values() if isinstance(sec, dict)]
    return "\n".join(p for p in parts if p)


def _fetch_smartrecruiters(name: str, slug: str, max_age_days: Optional[int], today: Optional[date]) -> list[Job]:
    base = f"https://api.smartrecruiters.com/v1/companies/{slug}/postings"
    items: list[dict] = []
    offset = 0
    while offset < SMARTRECRUITERS_MAX:
        payload = get_json(base, {"limit": 100, "offset": offset})
        content = payload.get("content", []) or []
        items.extend(content)
        offset += len(content)
        if not content or offset >= int(payload.get("totalFound", 0) or 0):
            break
    jobs = parse_smartrecruiters_list({"content": items}, name, slug)
    if max_age_days is not None and today is not None:
        in_window = [j for j in jobs if j.posted is None or (today - j.posted).days <= max_age_days]
        for job in in_window:  # detail calls only for postings that could still matter
            try:
                job.description = parse_smartrecruiters_detail(get_json(f"{base}/{job.requisition}"))
            except requests.RequestException:
                pass
    return jobs


def fetch_company(company: dict, max_age_days: Optional[int] = None, today: Optional[date] = None) -> list[Job]:
    ats = str(company.get("ats", "")).lower()
    slug = str(company.get("slug", "")).strip()
    name = company.get("name") or slug
    if not slug:
        raise ValueError("company entry has no slug")
    if ats == "greenhouse":
        payload = get_json(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs", {"content": "true"})
        return parse_greenhouse(payload, name, slug)
    if ats == "lever":
        payload = get_json(f"https://api.lever.co/v0/postings/{slug}", {"mode": "json"})
        return parse_lever(payload, name, slug)
    if ats == "ashby":
        payload = get_json(f"https://api.ashbyhq.com/posting-api/job-board/{slug}")
        return parse_ashby(payload, name, slug)
    if ats == "smartrecruiters":
        return _fetch_smartrecruiters(name, slug, max_age_days, today)
    raise ValueError(f"unsupported ATS '{ats}'")


def load_companies(path: Path) -> list[dict]:
    from jobagent.config import load_yaml  # local import keeps module import cheap

    data = load_yaml(path)
    entries = data.get("companies") if isinstance(data, dict) else data
    companies = []
    for entry in entries or []:
        if isinstance(entry, dict) and entry.get("ats") and entry.get("slug"):
            companies.append(entry)
    return companies


def fetch_all(
    companies: list[dict],
    *,
    workers: int = 12,
    max_age_days: Optional[int] = None,
    today: Optional[date] = None,
) -> tuple[list[Job], list[str]]:
    """Fetch every enabled board in parallel. Failures are collected, never fatal."""
    jobs: list[Job] = []
    errors: list[str] = []
    enabled = [c for c in companies if c.get("enabled", True)]
    with ThreadPoolExecutor(max_workers=max(1, int(workers))) as pool:
        futures = {pool.submit(fetch_company, c, max_age_days, today): c for c in enabled}
        for fut in as_completed(futures):
            company = futures[fut]
            try:
                jobs.extend(fut.result())
            except Exception as exc:  # network, 404, parse errors: record and continue
                errors.append(f"{company.get('ats')}:{company.get('slug')} -> {exc}")
    return jobs, errors
