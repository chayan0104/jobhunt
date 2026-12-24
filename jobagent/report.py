"""results/<run-id>/ writers: pipeline.csv (every job with its decision) and summary.md."""

from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path
from typing import Any

ROW_FIELDS = [
    "decision", "score", "title", "company", "location", "posted", "source",
    "needs_review", "url", "reasons", "gaps", "job_id", "reject_reason", "method",
]


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_pipeline_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=ROW_FIELDS, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def build_summary(
    run_id: str,
    stats: dict[str, Any],
    shortlist: list[dict[str, Any]],
    errors: list[str],
    browser: dict[str, Any],
    *,
    mock: bool,
    email_status: str,
) -> str:
    mode = "MOCK (offline fixtures; seen.json untouched; no email)" if mock else "live"
    funnel = [
        ("Fetched (ATS + browser)", stats["fetched"]),
        ("Duplicates removed", stats["duplicates"]),
        ("Passed prefilter", stats["prefilter_kept"]),
        ("Rejected by prefilter", stats["prefilter_rejected"]),
        ("Already applied (excluded)", stats["already_applied"]),
        ("Seen in earlier runs (skipped)", stats["seen_before"]),
        ("Scored", stats["screened"]),
        ("Shortlisted", stats["shortlisted"]),
        ("Above threshold, over digest cap", stats["overflow"]),
        ("Below threshold", stats["below_threshold"]),
    ]
    lines = [
        f"# jobagent run {run_id}",
        "",
        f"- Mode: {mode}",
        f"- Scorer: {stats['scorer']}",
        f"- Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
        "## Funnel",
        "",
        "| Stage | Count |",
        "|---|---|",
        *[f"| {label} | {count} |" for label, count in funnel],
    ]
    if browser.get("file"):
        lines += [
            "",
            "## Browser research",
            f"- File: {browser['file']}",
            f"- Rows read: {browser.get('rows', 0)}; skipped: {browser.get('skipped', 0)}",
        ]
    reasons = stats.get("reject_reasons") or {}
    if reasons:
        lines += ["", "## Prefilter rejections by reason", "", "| Reason | Count |", "|---|---|"]
        lines += [f"| {k} | {v} |" for k, v in sorted(reasons.items(), key=lambda kv: -kv[1])]
    lines += ["", "## Shortlist", ""]
    if not shortlist:
        lines.append("No roles reached the threshold this run.")
    for i, r in enumerate(shortlist, 1):
        lines.append(f"{i}. **{float(r['score']):.1f}** - {r['title']} @ {r['company']} ({r.get('location') or 'location not stated'})")
        lines.append(f"   - Posted: {r.get('posted') or 'undated'}{' (Needs review)' if r.get('needs_review') else ''} | Source: {r.get('source', '')}")
        lines.append(f"   - Link: {r.get('url') or 'n/a'}")
        if r.get("reasons"):
            lines.append(f"   - Why: {r['reasons']}")
        if r.get("gaps"):
            lines.append(f"   - Gaps: {r['gaps']}")
    lines += ["", "## Errors and warnings", ""]
    lines += [f"- {e}" for e in errors] or ["- none"]
    lines += ["", "## Email", "", f"- {email_status}", ""]
    return "\n".join(lines)
