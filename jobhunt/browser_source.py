"""Board source for listings researched in the browser (ego(lite) skill).

The /jobhunt browser stage writes results/<run-id>/AI-Job-Hunt.csv. This module
reads that CSV back into Job objects so browser-found roles go through the same
store/dedupe/digest path as the Greenhouse, Lever and Ashby boards.

No network and no scraping happens here. The CSV is the only input.
"""
from __future__ import annotations

import csv
import hashlib
from pathlib import Path

from .fetch import Job

# The slim shareable CSV (Title ... Official URL). Older wide CSVs carry all
# of these too, so they still import — their extra columns are used when
# present and simply absent (never required) in slim files.
REQUIRED_COLUMNS = {"Title", "Company", "Employment type", "Location",
                    "Remote eligibility", "Official URL"}


def find_latest_research_csv(results_dir: str | Path = "results") -> Path | None:
    """Newest run's CSV by mtime — what `run --browser-latest` merges in, so
    the browser skill's last sweep and the ATS poll land in ONE ranked digest
    instead of two reports. Prefers the run's AI-Job-Hunt-full.csv (full
    scoring columns) over the slim AI-Job-Hunt.csv when both exist."""
    base = Path(results_dir)
    if not base.exists():
        return None
    runs: dict[Path, list[Path]] = {}
    for p in base.glob("*/AI-Job-Hunt*.csv"):
        runs.setdefault(p.parent, []).append(p)
    if not runs:
        return None
    newest = max(runs.values(),
                 key=lambda ps: max(p.stat().st_mtime for p in ps))
    for p in newest:
        if p.name == "AI-Job-Hunt-full.csv":
            return p
    return sorted(newest, key=lambda p: p.stat().st_mtime, reverse=True)[0]


def _first_url(raw: str) -> str:
    for part in (raw or "").replace(";", ",").split(","):
        part = part.strip()
        if part.startswith("http"):
            return part
    return ""


def _source_from_url(url: str) -> str:
    low = (url or "").lower()
    names = (
        ("linkedin", "LinkedIn"),
        ("naukri", "Naukri"),
        ("foundit", "Foundit"),
        ("shine", "Shine"),
        ("instahyre", "Instahyre"),
        ("indeed", "Indeed"),
        ("cutshort", "Cutshort"),
        ("wellfound", "Wellfound"),
        ("hirist", "Hirist"),
        ("glassdoor", "Glassdoor"),
    )
    return next((name for key, name in names if key in low), "Browser")


def parse_research_csv(path: str | Path) -> list[Job]:
    """Parse an AI-Job-Hunt.csv (slim 6-column, or the older wide format)
    into Job objects. Wide-only fields (Score, skills, Listing status...)
    are optional: slim rows get a stable hash job_id and are re-screened
    downstream. Rows whose Listing status is closed or Already applied are
    skipped. Rows that are not verifiable keep their status in
    `salary`/`reason` so nothing is silently upgraded to a verified listing.
    """
    p = Path(path)
    with p.open(encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        missing = REQUIRED_COLUMNS - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"{p.name} is missing columns: {sorted(missing)}")

        jobs: list[Job] = []
        for row in reader:
            if not (row.get("Title") or "").strip() or not (row.get("Company") or "").strip():
                continue  # blank spacer row in a hand-edited slim CSV
            status = (row.get("Listing status") or "").strip().lower()
            if status in {"closed", "already applied"}:
                continue
            source = (row.get("Source") or "").strip()
            ref = (row.get("Requisition ID") or row.get("Job ID") or "").strip()
            url = (row.get("Official URL") or "").strip()
            if not url.startswith("http"):
                url = _first_url(row.get("Source URLs", ""))
            if not source or source.lower() in {"browser", "browser:browser"}:
                source = _source_from_url(url)
            if not ref:
                # Slim CSVs carry no ID column: derive a stable one so the
                # same row imports to the same job_id across runs.
                ref = hashlib.sha1(
                    f"{(row.get('Company') or '').strip()}|"
                    f"{(row.get('Title') or '').strip()}|{url}".encode()
                ).hexdigest()[:12]

            description_parts = [
                f"Required: {row.get('Required skills', '')}".strip(),
                f"Preferred: {row.get('Preferred skills', '')}".strip(),
                (row.get("Fit summary") or "").strip(),
            ]
            description = "\n\n".join(
                part for part in description_parts
                if part and part.rstrip().rstrip(":").strip().lower()
                not in ("required", "preferred"))
            if not description:
                # Slim CSVs have no JD text: give the screener what the row
                # does say instead of an empty description.
                description = " | ".join(part for part in (
                    (row.get("Title") or "").strip(),
                    (row.get("Company") or "").strip(),
                    (row.get("Employment type") or "").strip(),
                    (row.get("Location") or "").strip(),
                    (row.get("Remote eligibility") or "").strip(),
                ) if part and part.lower() != "not stated")

            official = (row.get("Official URL") or "").strip()
            score = None
            try:
                if (row.get("Score") or "").strip():
                    score = float(row["Score"])
            except ValueError:
                score = None  # "8.0/10"-style cells: keep the job, drop the parse

            jobs.append(Job(
                job_id=f"browser:{source}:{ref or row.get('Job ID', '').strip()}",
                ats=f"browser:{source}",
                company=(row.get("Company") or "").strip(),
                title=(row.get("Title") or "").strip(),
                location=(row.get("Location") or "").strip(),
                url=url,
                description=description,
                posted_at=(row.get("Posting date") or "").strip().lower()
                not in ("", "not stated", "unverified") and (row.get("Posting date") or "").strip() or None,
                salary=(row.get("Salary") or "").strip() or None,
                employment_type=(row.get("Employment type") or "").strip() or None,
                requisition_id=ref or None,
                remote_eligibility=(row.get("Remote eligibility") or "").strip() or None,
                listing_status=(row.get("Listing status") or "Unverified").strip() or "Unverified",
                required_skills=(row.get("Required skills") or "").strip(),
                preferred_skills=(row.get("Preferred skills") or "").strip(),
                official_url=official if official.startswith("http") else "",
                source_urls=[u for u in (official, url) if u],
                sources=[source] if source else [],
                score=score,
                reason=(row.get("Fit summary") or "").strip() or None,
                gaps=(row.get("Gaps") or "").strip(),
                questions=(row.get("Unresolved questions") or "").strip(),
                draft={"fit_summary": (row.get("Fit summary") or "").strip()}
                if (row.get("Fit summary") or "").strip() else {},
            ))
    return jobs
