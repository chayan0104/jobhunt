"""Run report in the browser-workflow's on-disk format.

The Python pipeline's native outputs are out/digest.html (the email) and
out/tracker.csv (the seen.json export). This module additionally writes the
format the original ego(lite) workflow used, so one run produces both:

    results/<run-id>/AI-Job-Hunt.csv      every scored candidate, ranked —
                                         the clean shareable list, exactly:
                                         Title, Company, Employment type,
                                         Location, Remote eligibility,
                                         Official URL
    results/<run-id>/AI-Job-Hunt-full.csv the same rows with the full scoring
                                         columns (score, skills, fit, gaps...);
                                         internal only, so a later
                                         `--browser-latest` merge re-imports
                                         with the evidence intact. Not mailed.
    results/<run-id>/summary.md           funnel, top matches, next steps
    drafts/<run-id>/J001-<co>-<role>-cover.md      (shortlisted only)
    drafts/<run-id>/J001-<co>-<role>-outreach.md   (when a draft exists)

Nothing here applies to jobs.
"""
from __future__ import annotations

import csv
import re
import unicodedata
from datetime import datetime
from pathlib import Path

from .fetch import Job
from .llm import format_breakdown

# The shareable results CSV: exactly these columns, in this order.
COLUMNS = [
    "Title", "Company", "Employment type", "Location",
    "Remote eligibility", "Official URL",
]

# Internal companion (AI-Job-Hunt-full.csv): the full scoring record, kept
# so browser_source can re-import a run without losing score/skills/fit.
FULL_COLUMNS = [
    "Job ID", "Review status", "Title", "Company", "Requisition ID",
    "Employment type", "Location", "Remote eligibility", "Salary",
    "Posting date", "Date checked", "Listing status", "Required skills",
    "Preferred skills", "Score", "Score breakdown", "Fit summary", "Gaps",
    "Unresolved questions", "Official URL", "Source URLs", "Source",
    "Draft files",
]

_BOARD_DISPLAY = {
    "linkedin": "LinkedIn",
    "naukri": "Naukri",
    "foundit": "Foundit",
    "shine": "Shine",
    "instahyre": "Instahyre",
    "indeed": "Indeed",
    "cutshort": "Cutshort",
    "wellfound": "Wellfound",
    "hirist": "Hirist",
    "glassdoor": "Glassdoor",
}


def _slug(text: str) -> str:
    text = unicodedata.normalize("NFKD", text or "")
    text = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    return text[:60] or "role"


def _safe(value) -> str:
    """CSV cells are text, never spreadsheet formulas (leading = + @ - |)."""
    s = "" if value is None else str(value)
    return ("'" + s) if s[:1] in ("=", "+", "@", "-", "|") else s


def run_id(now: datetime | None = None) -> str:
    stamp = (now or datetime.now()).strftime("%Y-%m-%d-%H%M")
    return stamp


class _PostingDesc(str):
    """Sort key: newest posting first, undated/unparseable last.

    Dates arrive as ISO strings from the ATS parsers and as free text
    ("2 days ago") from browser rows, so compare the ISO prefix when there
    is one and push everything else to the end rather than guessing."""
    def __new__(cls, value: str | None):
        text = (value or "").strip()
        iso = text[:10] if len(text) >= 10 and text[4:5] == "-" else ""
        return super().__new__(cls, iso)

    def __lt__(self, other: str) -> bool:  # newest (largest ISO) sorts first
        return str(self) > str(other)


def ranked_jobs(jobs: list[Job], shortlist_ids: set[str]) -> list[Job]:
    """The one canonical ranking (report CSV order, and the mail table):
    Shortlist first, then score, then core-skills score, then newest
    posting, then company/title."""
    return sorted(
        jobs,
        key=lambda j: (j.job_id not in shortlist_ids, -(j.score or 0),
                       -((j.score_breakdown or {}).get("core_skills") or 0),
                       _PostingDesc(j.posted_at), j.company, j.title),
    )


def _unique_dir(base: Path, name: str) -> Path:
    path = base / name
    n = 2
    while path.exists():
        path = base / f"{name}-{n}"
        n += 1
    return path


def write_report(jobs: list[Job], shortlist_ids: set[str], scanned: int,
                 passed_filters: int, stats: dict,
                 results_dir: str | Path = "results",
                 drafts_dir: str | Path = "drafts",
                 now: datetime | None = None,
                 source_stats: dict | None = None,
                 duplicates_removed: int = 0) -> tuple[Path, Path, list[Path]]:
    """Write CSV + summary + per-shortlist draft files.

    `jobs` is every new candidate that reached screening (scored or not);
    ranking is Shortlist first, then Needs review, score descending, then
    core-skills score, then newest posting (workflow section 5 tie-breaks).
    `source_stats` maps a source label to listings seen/opened/skipped so the
    summary can reconcile a broad multi-board run. Returns
    (run_dir, summary_path, attached_files).
    """
    now = now or datetime.now()
    rid = run_id(now)
    run_dir = _unique_dir(Path(results_dir), rid)
    run_dir.mkdir(parents=True, exist_ok=True)
    drafts_path = Path(drafts_dir) / run_dir.name
    checked = now.strftime("%Y-%m-%d")

    ordered = ranked_jobs(jobs, shortlist_ids)
    rank = {id(j): f"J{i:03d}" for i, j in enumerate(ordered, 1)}

    draft_files: dict[str, list[Path]] = {}
    for j in ordered:
        if j.job_id not in shortlist_ids:
            continue
        d = j.draft or {}
        base = f"{rank[id(j)]}-{_slug(j.company)}-{_slug(j.title)}"
        files = []
        if d.get("cover_note"):
            drafts_path.mkdir(parents=True, exist_ok=True)
            p = drafts_path / f"{base}-cover.md"
            p.write_text(
                "Draft — review before use\n\n"
                f"# {j.title} — {j.company}\n\n"
                f"Source: {j.url}\n\n{d['cover_note']}\n\n"
                "---\nReview notes (not part of the message):\n"
                f"- Fit: {d.get('fit_summary', '')}\n"
                f"- Tailored bullets: {'; '.join(d.get('tailored_bullets', []))}\n"
                f"- Gaps: {'; '.join(d.get('gaps', []))}\n"
                f"- Questions to ask: {'; '.join(d.get('questions_to_ask', []))}\n",
                encoding="utf-8")
            files.append(p)
        if d.get("outreach_note"):
            drafts_path.mkdir(parents=True, exist_ok=True)
            p = drafts_path / f"{base}-outreach.md"
            p.write_text(
                "Draft — review before use\n\n"
                f"# Outreach — {j.title} at {j.company}\n\n"
                f"Source: {j.url}\n\n{d['outreach_note']}\n",
                encoding="utf-8")
            files.append(p)
        draft_files[j.job_id] = files

    csv_path = run_dir / "AI-Job-Hunt.csv"
    full_path = run_dir / "AI-Job-Hunt-full.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh, \
            full_path.open("w", newline="", encoding="utf-8") as full_fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS)
        w.writeheader()
        full_w = csv.DictWriter(full_fh, fieldnames=FULL_COLUMNS)
        full_w.writeheader()
        for j in ordered:
            d = j.draft or {}
            status = "Shortlist" if j.job_id in shortlist_ids else "Needs review"
            fit = d.get("fit_summary") or j.reason or ""
            source_urls = list(dict.fromkeys(
                [u for u in (j.source_urls or []) + [j.official_url, j.url] if u]))
            board = next((s for s in (j.sources or [])
                          if not any(s.lower().startswith(a)
                                     for a in ("greenhouse", "lever", "ashby",
                                               "smartrecruiters"))),
                         None)
            unresolved = "; ".join(
                x for x in ([j.questions] if j.questions else [])
                + list(d.get("questions_to_ask") or [])) \
                or "Confirm the listing is still open and hires in India / target city."
            row = {
                "Job ID": rank[id(j)],
                "Review status": status,
                "Title": j.title,
                "Company": j.company,
                "Requisition ID": j.requisition_id or j.job_id.rsplit(":", 1)[-1],
                "Employment type": j.employment_type or "Not stated",
                "Location": j.location or "Not stated",
                "Remote eligibility": j.remote_eligibility
                or ("Remote (verify India eligibility)"
                    if "remote" in (j.location or "").lower() else "Not stated"),
                "Salary": j.salary or "Salary undisclosed",
                "Posting date": j.posted_at or "Not stated",
                "Date checked": checked,
                "Listing status": j.listing_status or "Unverified",
                "Required skills": j.required_skills or "Not stated",
                "Preferred skills": j.preferred_skills or "Not stated",
                "Score": "" if j.score is None else f"{j.score:.1f}",
                "Score breakdown": format_breakdown(j.score_breakdown or {})
                or f"Screen score {j.score:.1f}/10 (no rubric breakdown returned)"
                if j.score is not None else "",
                "Fit summary": fit,
                "Gaps": "; ".join(d.get("gaps") or []) or j.gaps or "",
                "Unresolved questions": unresolved,
                "Official URL": j.official_url or j.url,
                "Source URLs": "; ".join(source_urls),
                # Board name first when a signed-in board found it (LinkedIn,
                # Naukri...); ATS finds keep the company (ats) format.
                "Source": (_BOARD_DISPLAY.get(board.lower(), board)
                           if board else f"{j.company} ({j.ats})"),
                "Draft files": "; ".join(str(p) for p in draft_files.get(j.job_id, [])),
            }
            safe_row = {k: _safe(v) for k, v in row.items()}
            full_w.writerow(safe_row)
            w.writerow({k: safe_row[k] for k in COLUMNS})

    n_short = sum(1 for j in jobs if j.job_id in shortlist_ids)
    lines = [
        f"# Job hunt run {run_dir.name}",
        "",
        "## Counts (reconciled)",
        "",
        f"- Captured (all sources, before dedupe): {scanned}",
        f"- Duplicates removed (cross-source): {duplicates_removed}",
        f"- Passed title/location/freshness filters: {passed_filters}",
        f"- New candidates scored: {len(jobs)}",
        f"- Shortlist: {n_short}",
        f"- Needs review / below threshold: {len(jobs) - n_short}",
        f"- Tracker: {stats.get('tracked', 0)} seen · {stats.get('applied', 0)} applied",
        "",
    ]
    if source_stats:
        lines += [
            "## Per-source coverage",
            "",
            "| Source | Listings seen | Opened / merged in | Status |",
            "|---|---|---|---|",
        ]
        for label, st in source_stats.items():
            lines.append(f"| {label} | {st.get('seen', '')} | {st.get('opened', '')} "
                         f"| {st.get('status', '')} |")
        lines.append("")
    lines += ["## Top matches", ""]
    for j in ordered[:10]:
        tag = "Shortlist" if j.job_id in shortlist_ids else "Needs review"
        lines.append(f"- **{rank[id(j)]}** [{tag}] {j.title} — {j.company} "
                     f"({j.location or 'location not stated'}) — score "
                     f"{'n/a' if j.score is None else f'{j.score:.1f}'}/10 — {j.url}")
        if j.reason:
            lines.append(f"  - {j.reason}")
        if j.score_breakdown:
            lines.append(f"  - {format_breakdown(j.score_breakdown)}")
    lines += [
        "",
        "## Next steps",
        "",
        "Open each listing, confirm it is still open and India/target-city eligible,",
        "and apply yourself.",
        "Nothing was applied for and no messages were sent to anyone.",
        "",
        f"CSV: `results/{run_dir.name}/AI-Job-Hunt.csv` "
        f"(Title, Company, Employment type, Location, Remote eligibility, Official URL)",
        f"Full scoring record (internal, for re-import): "
        f"`results/{run_dir.name}/AI-Job-Hunt-full.csv`",
    ]
    summary_path = run_dir / "summary.md"
    summary_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    attached = [csv_path, summary_path]
    for files in draft_files.values():
        attached.extend(files)
    return run_dir, summary_path, attached
