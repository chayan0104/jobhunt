"""Fetch jobs from public ATS APIs. No auth, no scraping, no ToS risk."""
from __future__ import annotations

import html
import re
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, asdict, field
from typing import Any, Iterable

import requests

UA = {"User-Agent": "jobhunt/1.0 (personal job search agent)"}
TIMEOUT = 20

_TAG = re.compile(r"<[^>]+>")
_WS = re.compile(r"[ \t\r\f\v]+")
_NL = re.compile(r"\n{3,}")


def strip_html(raw: str | None) -> str:
    if not raw:
        return ""
    text = html.unescape(raw)
    text = re.sub(r"<\s*(br|/p|/div|/li|/h[1-6])\s*/?>", "\n", text, flags=re.I)
    text = _TAG.sub(" ", text)
    text = html.unescape(text)
    text = _WS.sub(" ", text)
    text = _NL.sub("\n\n", text)
    return text.strip()


@dataclass
class Job:
    job_id: str          # stable global id for dedupe: "<ats>:<slug>:<id>"
    ats: str
    company: str
    title: str
    location: str
    url: str
    description: str
    posted_at: str | None = None
    salary: str | None = None
    # filled in later by the pipeline
    score: float | None = None
    reason: str | None = None
    draft: dict[str, Any] = field(default_factory=dict)
    # --- broad-search fields (browser boards + merged sources) -------------
    # All optional so the ATS parsers and older fixtures keep working unchanged.
    # Missing stays missing: report.py renders "Not stated"/"Unverified"
    # rather than inventing values for these.
    employment_type: str | None = None
    requisition_id: str | None = None
    remote_eligibility: str | None = None
    listing_status: str = "Unverified"   # Open | Closed | Already applied | Unverified
    required_skills: str = ""
    preferred_skills: str = ""
    official_url: str = ""
    apply_url: str = ""          # direct application page, when the ATS exposes one (mail button target)
    source_urls: list[str] = field(default_factory=list)  # every URL this role was seen at
    sources: list[str] = field(default_factory=list)      # board names this role was seen on
    # 5-dimension rubric (core 4 + experience 2 + seniority 2 + practical 1
    # + preferred 1 = 10); {} when a scorer only returned a bare 0-10 score.
    score_breakdown: dict[str, float] = field(default_factory=dict)
    gaps: str = ""          # screen-stage gaps, before drafting fills draft["gaps"]
    questions: str = ""     # screen-stage unresolved questions

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


# --------------------------------------------------------------------------
# Adapters. Each takes the raw JSON body and returns list[Job].
# Keeping parse separate from HTTP is what makes offline testing possible.
# --------------------------------------------------------------------------

def parse_greenhouse(slug: str, company: str, body: Any) -> list[Job]:
    out = []
    for j in (body or {}).get("jobs", []):
        loc = (j.get("location") or {}).get("name") or ""
        out.append(Job(
            job_id=f"greenhouse:{slug}:{j.get('id')}",
            ats="greenhouse",
            company=company,
            title=(j.get("title") or "").strip(),
            location=loc.strip(),
            url=j.get("absolute_url") or "",
            apply_url=j.get("absolute_url") or "",
            description=strip_html(j.get("content")),
            # first_published is the posting age; updated_at bumps on every
            # edit and would keep ancient roles "fresh" forever.
            posted_at=j.get("first_published") or j.get("updated_at"),
            requisition_id=str(j.get("requisition_id") or ""),
        ))
    return out


def parse_lever(slug: str, company: str, body: Any) -> list[Job]:
    out = []
    for j in (body or []):
        cats = j.get("categories") or {}
        # Lever splits the JD across descriptionPlain + a `lists` array.
        chunks = [j.get("descriptionPlain") or strip_html(j.get("description"))]
        for lst in (j.get("lists") or []):
            chunks.append(str(lst.get("text") or ""))
            chunks.append(strip_html(lst.get("content")))
        chunks.append(j.get("additionalPlain") or strip_html(j.get("additional")))
        ts = j.get("createdAt")
        posted = None
        if isinstance(ts, (int, float)):
            posted = time.strftime("%Y-%m-%d", time.gmtime(ts / 1000))
        out.append(Job(
            job_id=f"lever:{slug}:{j.get('id')}",
            ats="lever",
            company=company,
            title=(j.get("text") or "").strip(),
            location=(cats.get("location") or "").strip(),
            url=j.get("hostedUrl") or j.get("applyUrl") or "",
            apply_url=j.get("applyUrl") or "",
            description="\n\n".join(c for c in chunks if c).strip(),
            posted_at=posted,
            salary=cats.get("commitment"),
        ))
    return out


def parse_ashby(slug: str, company: str, body: Any) -> list[Job]:
    out = []
    for j in (body or {}).get("jobs", []):
        if j.get("isListed") is False:
            continue
        comp = j.get("compensation") or {}
        salary = None
        summary = comp.get("compensationTierSummary") or comp.get("summaryComponents")
        if isinstance(summary, str):
            salary = summary
        out.append(Job(
            job_id=f"ashby:{slug}:{j.get('id')}",
            ats="ashby",
            company=company,
            title=(j.get("title") or "").strip(),
            location=(j.get("location") or "").strip(),
            url=j.get("jobUrl") or j.get("applyUrl") or "",
            apply_url=j.get("applyUrl") or "",
            description=(j.get("descriptionPlain") or strip_html(j.get("descriptionHtml")) or "").strip(),
            posted_at=j.get("publishedAt"),
            salary=salary,
        ))
    return out


def parse_smartrecruiters(slug: str, company: str, body: Any) -> list[Job]:
    """SmartRecruiters list page: titles/location/dates only, no JD text —
    the description lives on the detail endpoint (see fetch_job_detail).
    That fits the two-phase fetch: prefilter on the light list, then pay
    for one detail request per survivor."""
    out = []
    for j in (body or {}).get("content", []):
        loc = j.get("location") or {}
        ident = (j.get("company") or {}).get("identifier") or slug
        pid = j.get("id")
        out.append(Job(
            job_id=f"smartrecruiters:{slug}:{pid}",
            ats="smartrecruiters",
            company=company,
            title=(j.get("name") or "").strip(),
            location=(loc.get("fullLocation") or "").strip(),
            url=f"https://jobs.smartrecruiters.com/{ident}/{pid}",
            description="",
            posted_at=j.get("releasedDate"),
            employment_type=((j.get("typeOfEmployment") or {}).get("label") or None),
            requisition_id=str(j.get("refNumber") or ""),
        ))
    return out


def parse_smartrecruiters_detail(job: Job, body: Any) -> Job:
    """Merge one SmartRecruiters detail response into the light list job."""
    if not isinstance(body, dict):
        return job
    sections = (((body.get("jobAd") or {}).get("sections")) or {})
    text = "\n\n".join(
        strip_html((sections.get(k) or {}).get("text"))
        for k in ("jobDescription", "qualifications", "additionalInformation"))
    if text.strip():
        job.description = text.strip()
    job.url = body.get("postingUrl") or job.url
    job.apply_url = body.get("applyUrl") or job.url
    return job


ENDPOINTS = {
    "greenhouse": ("https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content={content}", parse_greenhouse),
    "lever":      ("https://api.lever.co/v0/postings/{slug}?mode=json", parse_lever),
    "ashby":      ("https://api.ashbyhq.com/posting-api/job-board/{slug}?includeCompensation=true", parse_ashby),
    "smartrecruiters": ("https://api.smartrecruiters.com/v1/companies/{slug}/postings?limit=100&offset={offset}", parse_smartrecruiters),
}
# Boards whose list endpoint already carries full JD text — no detail phase.
_FULL_LIST_ATS = {"lever", "ashby"}


def fetch_board(ats: str, slug: str, company: str | None = None,
                session: requests.Session | None = None,
                content: bool = True) -> list[Job]:
    """Hit one company's public board. Returns [] on any failure (never raises).

    `content=False` (Greenhouse only) lists titles/locations/dates without
    JD bodies — the payload for a 900-job board drops from megabytes to
    kilobytes, and only prefilter survivors pay for a detail fetch.
    """
    if ats not in ENDPOINTS:
        raise ValueError(f"unknown ATS: {ats}")
    url_tpl, parser = ENDPOINTS[ats]
    sess = session or requests
    try:
        if ats == "smartrecruiters":  # paginated list endpoint
            out: list[Job] = []
            offset = 0
            for _ in range(10):  # hard stop: 1000 postings is beyond any board we poll
                r = sess.get(url_tpl.format(slug=slug, offset=offset),
                             headers=UA, timeout=TIMEOUT)
                if r.status_code != 200:
                    print(f"  ! {ats}/{slug} -> HTTP {r.status_code}")
                    return out
                body = r.json()
                page = parser(slug, company or slug, body)
                out.extend(page)
                offset += len(page)
                total = body.get("totalFound")
                if not page or (isinstance(total, int) and offset >= total):
                    break
            return out
        r = sess.get(url_tpl.format(slug=slug, content=str(content).lower()),
                     headers=UA, timeout=TIMEOUT)
        if r.status_code != 200:
            print(f"  ! {ats}/{slug} -> HTTP {r.status_code}")
            return []
        return parser(slug, company or slug, r.json())
    except Exception as e:  # dead slug, rate limit, network blip
        print(f"  ! {ats}/{slug} -> {type(e).__name__}: {e}")
        return []


def _slug_and_id(job: Job) -> tuple[str, str]:
    parts = job.job_id.split(":")
    return (parts[1] if len(parts) > 1 else "", parts[2] if len(parts) > 2 else "")


def fetch_job_detail(job: Job, session: requests.Session | None = None) -> Job:
    """Populate description (and canonical URLs) for a light-list survivor.

    Greenhouse and SmartRecruiters list endpoints omit the JD; Lever/Ashby
    lists already carry it, so those jobs pass through untouched. Any
    failure leaves the light job as-is (title-only screening still works).
    """
    if job.ats in _FULL_LIST_ATS or job.description:
        return job
    slug, pid = _slug_and_id(job)
    if not slug or not pid:
        return job
    sess = session or requests
    try:
        if job.ats == "greenhouse":
            url = f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs/{pid}"
            r = sess.get(url, headers=UA, timeout=TIMEOUT)
            if r.status_code != 200:
                return job
            parsed = parse_greenhouse(slug, job.company, {"jobs": [r.json()]})
            if parsed and parsed[0].description:
                job.description = parsed[0].description
        elif job.ats == "smartrecruiters":
            url = f"https://api.smartrecruiters.com/v1/companies/{slug}/postings/{pid}"
            r = sess.get(url, headers=UA, timeout=TIMEOUT)
            if r.status_code != 200:
                return job
            parse_smartrecruiters_detail(job, r.json())
    except Exception as e:
        print(f"  ! detail {job.job_id} -> {type(e).__name__}: {e}")
    return job


def hydrate(jobs: list[Job], max_workers: int = 8) -> list[Job]:
    """Fetch JD bodies for light survivors, in parallel, in place."""
    todo = [j for j in jobs if j.ats not in _FULL_LIST_ATS and not j.description]
    if not todo:
        return jobs
    def _one(j: Job) -> Job:
        return fetch_job_detail(j, session=requests.Session())
    with ThreadPoolExecutor(max_workers=max_workers) as ex:
        list(ex.map(_one, todo))
    filled = sum(1 for j in todo if j.description)
    print(f"  detail fetch: {filled}/{len(todo)} surviving listings hydrated with JD text")
    return jobs


def fetch_all(companies: Iterable[dict], sleep: float = 0.0,
              greenhouse_content: bool = True, max_workers: int = 8) -> list[Job]:
    """Fetch every board in parallel (one Session per worker — sessions are
    not thread-safe), preserving companies.yaml order in the output."""
    companies = list(companies)
    def _one(c: dict) -> list[Job]:
        return fetch_board(c["ats"], c["slug"], c.get("name"),
                           session=requests.Session(), content=greenhouse_content)
    with ThreadPoolExecutor(max_workers=max_workers) as ex:
        results = list(ex.map(_one, companies))
    jobs: list[Job] = []
    for c, got in zip(companies, results):
        if got:
            print(f"  {c.get('name') or c['slug']:<28} {len(got):>4} jobs  ({c['ats']})")
        jobs.extend(got)
        if sleep:
            time.sleep(sleep)
    return jobs
