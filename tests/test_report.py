"""Report writer: the merged browser-format outputs (results/ + drafts/)."""
from __future__ import annotations

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from jobhunt import report
from jobhunt.fetch import Job


def _jobs():
    return [
        Job(job_id="greenhouse:acme:1", ats="greenhouse", company="Acme Bank",
            title="Senior DevOps Engineer", location="Bengaluru, India",
            url="https://example.com/1", description="Jenkins on EKS",
            posted_at="2026-12-10", score=8.5, reason="strong AWS/EKS match",
            draft={"fit_summary": "Fits the platform work.",
                   "tailored_bullets": ["Built Jenkins pipelines for 40+ apps"],
                   "gaps": ["No ServiceNow"],
                   "cover_note": "Cover text here.",
                   "outreach_note": "Short outreach here.",
                   "questions_to_ask": ["How is on-call split?"]}),
        Job(job_id="lever:acme:2", ats="lever", company="Acme",
            title="DevOps Engineer", location="Remote - India",
            url="https://example.com/2", description="Terraform",
            posted_at="2026-12-09", score=5.0, reason="plausible but gaps"),
    ]


def test_write_report_merges_both_formats(tmp_path):
    jobs = _jobs()
    run_dir, summary, attached = report.write_report(
        jobs, {jobs[0].job_id}, scanned=2000, passed_filters=40,
        stats={"tracked": 2, "applied": 0},
        results_dir=tmp_path / "results", drafts_dir=tmp_path / "drafts")

    csv_path = run_dir / "AI-Job-Hunt.csv"
    assert csv_path.exists() and summary.exists()
    assert csv_path in attached and summary in attached

    rows = list(csv.DictReader(csv_path.open(encoding="utf-8")))
    assert list(rows[0].keys()) == [
        "Title", "Company", "Employment type", "Location",
        "Remote eligibility", "Official URL",
    ] == report.COLUMNS
    # shortlist first, then Needs review — order survives the slim columns
    assert [r["Title"] for r in rows] == ["Senior DevOps Engineer", "DevOps Engineer"]
    assert rows[0]["Location"] == "Bengaluru, India"
    assert rows[1]["Remote eligibility"] == "Remote (verify India eligibility)"
    assert "example.com/1" in rows[0]["Official URL"]

    # full scoring record lives in the internal companion file, not the mail
    full_path = run_dir / "AI-Job-Hunt-full.csv"
    assert full_path.exists() and full_path not in attached
    full_rows = list(csv.DictReader(full_path.open(encoding="utf-8")))
    assert list(full_rows[0].keys()) == report.FULL_COLUMNS
    assert [r["Job ID"] for r in full_rows] == ["J001", "J002"]
    assert full_rows[0]["Review status"] == "Shortlist"
    assert full_rows[0]["Score"] == "8.5"
    assert full_rows[0]["Salary"] == "Salary undisclosed"   # no floor (preferences.md)
    assert full_rows[1]["Review status"] == "Needs review"

    names = sorted(p.name for p in (tmp_path / "drafts" / run_dir.name).glob("*.md"))
    assert names == [
        "J001-acme-bank-senior-devops-engineer-cover.md",
        "J001-acme-bank-senior-devops-engineer-outreach.md",
    ]
    # every attached file exists (mailer skips missing ones silently)
    assert all(p.exists() for p in attached)


def test_csv_cells_cannot_become_spreadsheet_formulas(tmp_path):
    jobs = _jobs()
    jobs[0].title = "=SUM(A1:A9)"
    jobs[0].draft = {}
    run_dir, _, _ = report.write_report(
        jobs, set(), scanned=1, passed_filters=1, stats={},
        results_dir=tmp_path / "r", drafts_dir=tmp_path / "d")
    rows = list(csv.DictReader((run_dir / "AI-Job-Hunt.csv").open(encoding="utf-8")))
    assert rows[0]["Title"].startswith("'=")
    full_rows = list(csv.DictReader(
        (run_dir / "AI-Job-Hunt-full.csv").open(encoding="utf-8")))
    assert full_rows[0]["Title"].startswith("'=")
