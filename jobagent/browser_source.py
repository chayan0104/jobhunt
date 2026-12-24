"""Reads results/<run-id>/AI-Job-Hunt.csv (written by the jobagent-research skill) into Job objects.

Expected columns: Title, Company, Location, URL, Source, Posted, Notes (header match is case-insensitive).
Rows noted 'Already applied' are excluded. Undated rows are kept and flagged 'Needs review'.
"""

from __future__ import annotations

import csv
import re
from datetime import date, timedelta
from pathlib import Path
from typing import Optional

from jobagent.fetch import Job, coerce_date
from jobagent.boards import slugify

ALREADY_APPLIED_RE = re.compile(r"already applied", re.I)


def parse_posted(text: str, today: date) -> Optional[date]:
    raw = (text or "").strip().lower()
    if not raw or raw in {"needs review", "unknown", "n/a", "-", "undated"}:
        return None
    if raw in {"today", "just now", "few hours ago"} or re.search(r"\d+\s*(hour|minute)s?\s*ago", raw):
        return today
    if raw == "yesterday":
        return today - timedelta(days=1)
    m = re.search(r"(\d+)\s*(?:day|days|d)\s*ago", raw)
    if m:
        return today - timedelta(days=int(m.group(1)))
    m = re.search(r"(\d+)\s*(?:week|weeks|w)\s*ago", raw)
    if m:
        return today - timedelta(days=7 * int(m.group(1)))
    return coerce_date(raw)


def read_browser_csv(path: Path, today: date) -> tuple[list[Job], list[dict[str, str]]]:
    jobs: list[Job] = []
    skipped: list[dict[str, str]] = []
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        headers = {(h or "").strip().lower(): h for h in (reader.fieldnames or [])}

        def get(row: dict, name: str) -> str:
            key = headers.get(name)
            return (row.get(key) or "").strip() if key else ""

        for row in reader:
            title, company = get(row, "title"), get(row, "company")
            if not title and not company:
                continue
            notes = get(row, "notes")
            if ALREADY_APPLIED_RE.search(notes):
                skipped.append({"title": title, "company": company, "reason": "already applied"})
                continue
            posted = parse_posted(get(row, "posted"), today)
            source_label = slugify(get(row, "source") or "browser") or "browser"
            job = Job(
                title=title,
                company=company,
                location=get(row, "location"),
                url=get(row, "url"),
                source=f"browser:{source_label}",
                posted=posted,
                description=notes,
                notes=notes,
            )
            job.needs_review = posted is None or "needs review" in notes.lower()
            jobs.append(job)
    return jobs, skipped


def latest_browser_csv(results_dir: Path) -> Optional[Path]:
    if not results_dir.is_dir():
        return None
    candidates = sorted(
        (p for p in results_dir.glob("*/AI-Job-Hunt.csv") if p.is_file()),
        key=lambda p: p.parent.name,
    )
    return candidates[-1] if candidates else None
