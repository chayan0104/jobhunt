"""Broad-search additions: board plan, targets parsing, cross-source dedupe,
the 5-dimension rubric, needs-review classification, and full digest cards.

Offline only — no network, no ego(lite), no API key. The board URLs are pure
string builders; the browser sweep itself stays a manual/skill step whose CSV
this pipeline consumes.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from jobhunt import boards, digest, llm  # noqa: E402
from jobhunt.browser_source import find_latest_research_csv, parse_research_csv  # noqa: E402
from jobhunt.dedupe import canonical_url, dedupe  # noqa: E402
from jobhunt.fetch import Job  # noqa: E402
from jobhunt.prefilter import review_reasons  # noqa: E402
from jobhunt.providers import Provider  # noqa: E402

FILTERS = {"locations": ["kolkata", "bengaluru", "india"], "allow_remote": True}


def job(**kw) -> Job:
    base = dict(job_id="greenhouse:zeta:1", ats="greenhouse", company="Zeta",
                title="Site Reliability Engineer II", location="Mumbai, India",
                url="https://jobs.lever.co/zeta/abc", description="EKS Terraform Jenkins on-call")
    base.update(kw)
    return Job(**base)


# ---------------------------------------------------------------- boards ----

def test_search_urls_carry_the_board_filters():
    li = boards.search_url("linkedin", "DevOps Engineer", "India")
    assert "linkedin.com/jobs/search" in li and "f_TPR=r1209600" in li  # past 14 days
    assert "fromage=14" in boards.search_url("indeed", "DevOps Engineer", "Pune")
    assert "experienceRanges=4~8" in boards.search_url("foundit", "DevOps Engineer")
    assert boards.search_url("naukri", "AWS DevOps Engineer").startswith(
        "https://www.naukri.com/aws-devops-engineer-jobs")
    assert "shine.com/job-search/devsecops-engineer-jobs" in boards.search_url(
        "shine", "DevSecOps Engineer")


def test_plan_gives_every_signed_in_board_one_search_per_title_family():
    plan = boards.build_search_plan({})
    by_label = plan.by_source()
    for label in ("LinkedIn", "Naukri", "Foundit", "Shine", "Instahyre"):
        families = {s.title_family for s in by_label[label]}
        assert {"devops", "devsecops", "sre-platform", "cloud-infra"} <= families, label
    # Instahyre leads with matched opportunities, not a keyword search.
    assert by_label["Instahyre"][0].action == "matched"
    # Indeed is try-once; unsigned optional boards are reported, not searched.
    assert all(s.action == "try_once" for s in by_label["Indeed"])
    assert any("Cutshort" in s for s in plan.skipped)


def test_plan_honours_config_sign_in_overrides():
    plan = boards.build_search_plan({"boards": {"cutshort": {"signed_in": True}}})
    assert "Cutshort" in plan.by_source()
    assert not any("Cutshort" in s for s in plan.skipped)


def test_targets_md_parses_all_four_priority_sections():
    targets = boards.parse_targets((ROOT / "targets.md").read_text(encoding="utf-8"))
    assert len(targets) == 100
    counts = {n: len(boards.targets_for_section(targets, n)) for n in (1, 2, 3, 4)}
    assert counts == {1: 21, 2: 18, 3: 29, 4: 32}
    assert boards.targets_for_section(targets, 1)[0].company == "Intellect Design Arena"
    assert all(t.careers_url.startswith("https://") for t in targets)


# ---------------------------------------------------------------- dedupe ----

def test_canonical_url_strips_tracking_params():
    messy = "https://www.linkedin.com/jobs/view/123/?utm_source=feed&currentJobId=9#top"
    assert canonical_url(messy) == "https://www.linkedin.com/jobs/view/123"


def test_same_role_on_ats_and_linkedin_merges_to_one_job():
    ats = job()
    board = job(job_id="browser:linkedin:J003", ats="browser:linkedin",
                url="https://www.linkedin.com/jobs/view/999",
                sources=["LinkedIn"])
    merged, removed = dedupe([ats, board])
    assert removed == 1 and len(merged) == 1
    kept = merged[0]
    assert kept.url == ats.url                      # official URL wins
    assert "LinkedIn" in kept.sources
    assert board.url in kept.source_urls            # both links preserved


def test_distinct_requisitions_do_not_merge():
    a = job()
    b = job(job_id="greenhouse:zeta:2", location="Pune, India",
            url="https://boards.greenhouse.io/zeta/jobs/2",
            description="Totally different payments platform role in Pune")
    merged, removed = dedupe([a, b])
    assert removed == 0 and len(merged) == 2


# ----------------------------------------------------------------- rubric ---

def test_breakdown_is_clamped_aliased_and_summed_with_floor_of_one():
    bd = llm.clamp_breakdown({"core": 99, "experience": 1.5, "seniority": -2,
                              "practical": 1, "preferred_quals": 0.5})
    assert bd == {"core_skills": 4.0, "relevant_experience": 1.5,
                  "seniority_scope": 0.0, "practical_fit": 1.0, "preferred": 0.5}
    assert llm.rubric_total(bd) == 7.0
    assert llm.rubric_total({"core_skills": 0.0}) == 1.0     # reported floor
    assert llm.clamp_breakdown({"score": 8}) == {}           # bare score -> {}
    assert "Core skills 4/4" in llm.format_breakdown(bd)


class _Stub(Provider):
    name = "stub"

    def __init__(self, reply):
        self.reply = reply

    def complete(self, model, system, user, max_tokens, json_mode=False):
        return self.reply


def test_screen_uses_rubric_sum_and_keeps_gaps_and_questions():
    j = job()
    reply = json.dumps([{
        "job_id": j.job_id,
        "breakdown": {"core_skills": 3.5, "relevant_experience": 1.5,
                      "seniority_scope": 1.5, "practical_fit": 1.0, "preferred": 0.5},
        "reason": "EKS/Terraform match", "gaps": "Ansible not evidenced",
        "questions": "Confirm Mumbai hybrid days"}])
    llm.screen([j], {"core_skills": ["Kubernetes"]}, provider=_Stub(reply), model="m")
    assert j.score == 8.0                      # 3.5+1.5+1.5+1+0.5, not a bare score
    assert j.gaps == "Ansible not evidenced"
    assert j.questions == "Confirm Mumbai hybrid days"


def test_keyword_screen_emits_the_same_rubric_shape():
    j = job()
    profile = {"core_skills": ["Kubernetes", "Terraform", "Jenkins"],
               "target_titles": ["Site Reliability Engineer"], "seniority": "mid"}
    llm.keyword_screen([j], profile)
    assert set(j.score_breakdown) == set(llm.RUBRIC_MAX)
    assert j.score_breakdown["core_skills"] > 0
    assert abs(j.score - max(1.0, sum(j.score_breakdown.values()))) < 0.05


# ------------------------------------------------------- needs review -------

def test_undated_and_unverified_remote_are_needs_review_not_dropped():
    undated = job(posted_at=None)
    assert any("date" in r.lower() for r in review_reasons(undated, FILTERS))
    global_remote = job(location="Remote - Global", posted_at="2026-12-10")
    assert any("India" in r for r in review_reasons(global_remote, FILTERS))
    verified = job(location="Remote - India", posted_at="2026-12-10")
    assert review_reasons(verified, FILTERS) == []


# ------------------------------------------------------- browser source -----

def _write_research_csv(path: Path, rows: list[dict]) -> Path:
    cols = ["Job ID", "Review status", "Title", "Company", "Requisition ID",
            "Employment type", "Location", "Remote eligibility", "Salary",
            "Posting date", "Date checked", "Listing status", "Required skills",
            "Preferred skills", "Score", "Score breakdown", "Fit summary",
            "Gaps", "Unresolved questions", "Official URL", "Source URLs",
            "Source", "Draft files"]
    base = {c: "" for c in cols}
    base.update({"Job ID": "J001", "Title": "DevOps Engineer", "Company": "Groww",
                 "Location": "Remote - India", "Source URLs": "https://www.naukri.com/x",
                 "Source": "Naukri", "Score": "8.0", "Listing status": "Open",
                 "Posting date": "2026-12-11", "Salary": "Salary undisclosed"})
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({**base, **r})
    return path


def test_browser_csv_import_carries_rubric_fields_and_skips_closed(tmp_path):
    p = _write_research_csv(tmp_path / "AI-Job-Hunt.csv", [
        {"Required skills": "AWS, EKS", "Employment type": "Permanent",
         "Gaps": "Go not evidenced"},
        {"Job ID": "J002", "Title": "Old Role", "Listing status": "Closed"},
        {"Job ID": "J003", "Title": "Applied Role", "Listing status": "Already applied"},
    ])
    jobs = parse_research_csv(p)
    assert len(jobs) == 1
    found = jobs[0]
    assert found.score == 8.0 and found.required_skills == "AWS, EKS"
    assert found.employment_type == "Permanent" and found.sources == ["Naukri"]
    assert found.gaps == "Go not evidenced"
    assert found.listing_status == "Open" and found.posted_at == "2026-12-11"


def test_slim_six_column_csv_imports_with_stable_ids(tmp_path):
    cols = ["Title", "Company", "Employment type", "Location",
            "Remote eligibility", "Official URL"]
    p = tmp_path / "AI-Job-Hunt.csv"
    with p.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerow({"Title": "DevOps Engineer", "Company": "Groww",
                    "Employment type": "Full-time", "Location": "Remote - India",
                    "Remote eligibility": "Remote in India",
                    "Official URL": "https://www.naukri.com/x"})
        w.writerow({c: "" for c in cols})  # blank spacer row: skipped
    jobs = parse_research_csv(p)
    assert len(jobs) == 1
    found = jobs[0]
    assert found.title == "DevOps Engineer" and found.company == "Groww"
    assert found.employment_type == "Full-time"
    assert found.remote_eligibility == "Remote in India"
    assert found.official_url == "https://www.naukri.com/x"
    assert found.score is None and found.job_id.startswith("browser:")
    assert "Groww" in found.description  # screener still gets the row's facts
    assert parse_research_csv(p)[0].job_id == found.job_id  # stable across runs


def test_latest_research_csv_picks_newest_run(tmp_path):
    import os
    older = tmp_path / "2026-12-01-0900"
    older.mkdir()
    old_csv = _write_research_csv(older / "AI-Job-Hunt.csv", [{}])
    newer = tmp_path / "2026-12-14-1459"
    newer.mkdir()
    new_csv = _write_research_csv(newer / "AI-Job-Hunt.csv", [{}])
    # Pin mtimes: two writes inside one filesystem timestamp tick would tie.
    os.utime(old_csv, (1_000_000, 1_000_000))
    os.utime(new_csv, (2_000_000, 2_000_000))
    assert find_latest_research_csv(tmp_path) == new_csv


def test_only_last_14_days_pass_every_run():
    """Standing rule: config ships max_age_days=14, and a 15+-day-old posting
    is dropped by the prefilter while a fresh one is kept."""
    import yaml
    from datetime import datetime, timedelta, timezone
    cfg = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
    assert cfg["filters"]["max_age_days"] == 14
    assert cfg["limits"]["max_age_days"] == 14
    from jobhunt.prefilter import prefilter
    fresh = job(posted_at=(datetime.now(timezone.utc) - timedelta(days=3)).date().isoformat())
    old = job(job_id="lever:zeta:old", posted_at=(datetime.now(timezone.utc) - timedelta(days=20)).date().isoformat())
    kept = prefilter([fresh, old], cfg["filters"])
    assert [j.job_id for j in kept] == [fresh.job_id]


def test_mail_button_links_straight_to_the_apply_page():
    from jobhunt.fetch import parse_lever
    from jobhunt import mock
    j = parse_lever("quantstack", "QuantStack", mock.LEVER["quantstack"])[0]
    assert j.apply_url.endswith("/apply")
    _, doc = digest.build([job(score=8.0, apply_url="https://jobs.lever.co/zeta/abc/apply")],
                          scanned=1, candidates=1, stats={})
    assert 'href="https://jobs.lever.co/zeta/abc/apply"' in doc
    assert "Apply directly" in doc


# ----------------------------------------------------------------- digest ---

def test_every_mail_card_is_complete_even_without_a_draft():
    """The Zeta-card standard, for all: a screen-only job still gets score,
    breakdown, Why it fits, gaps, verify-first questions and an explicit
    'draft not generated' note instead of blank sections."""
    bare = job(score=7.0, reason="Mid-level SRE II fits his EKS background",
               gaps="Ansible, Go not evidenced", questions="Confirm Mumbai location",
               score_breakdown={"core_skills": 3.0, "relevant_experience": 1.5,
                                "seniority_scope": 1.5, "practical_fit": 1.0,
                                "preferred": 0.0})
    drafted = job(job_id="lever:zeta:2", title="DevOps Engineer", score=8.5,
                  reason="strong match",
                  draft={"fit_summary": "Fits.", "tailored_bullets": ["Built pipelines"],
                         "gaps": ["No Go"], "cover_note": "Cover text.",
                         "outreach_note": "Outreach text.",
                         "questions_to_ask": ["On-call split?"]})
    _, doc = digest.build([bare, drafted], scanned=10, candidates=2, stats={})
    for needle in ("Why it fits", "Honest gaps", "Ansible, Go not evidenced",
                   "Confirm Mumbai location", "Score breakdown",
                   "Draft not generated", "Cover text.", "Outreach text.",
                   "Built pipelines", "Apply directly"):
        assert needle in doc, needle


def test_mail_body_carries_full_results_table_with_apply_links():
    """The whole result CSV goes in the mail body: all six columns, every
    candidate (not just the shortlist cards), Official URL as a direct
    Apply link — in the order given (CSV ranking)."""
    short = job(job_id="lever:zeta:1", title="AWS DevOps Engineer", score=9.0,
                employment_type="Full-time", official_url="https://example.com/official/1",
                apply_url="https://jobs.lever.co/zeta/apply1")
    review = job(job_id="browser:linkedin:J002", title="DevOps Engineer", score=5.0,
                 company="Groww", location="Remote - India", employment_type="Permanent",
                 official_url="https://www.linkedin.com/jobs/view/42")
    _, doc = digest.build([short], scanned=100, candidates=2, stats={},
                          all_jobs=[short, review])
    for col in ("Title", "Company", "Employment type", "Location",
                "Remote eligibility", "Official URL"):
        assert col in doc, col
    assert "All 2 results" in doc
    # shortlist apply_url wins; needs-review row links its official URL
    assert 'href="https://jobs.lever.co/zeta/apply1"' in doc
    assert 'href="https://www.linkedin.com/jobs/view/42"' in doc
    assert doc.count("Apply&nbsp;→") == 2
    assert "Remote - India" in doc and "Groww" in doc
    # CSV order preserved in the table
    assert doc.index("AWS DevOps Engineer") < doc.index("https://www.linkedin.com/jobs/view/42")


def test_mail_text_part_lists_csv_rows_with_apply_urls():
    rows = [job(job_id="lever:zeta:1", title="AWS DevOps Engineer", score=9.0,
                employment_type="Full-time",
                apply_url="https://jobs.lever.co/zeta/apply1"),
            job(job_id="lever:zeta:2", title="Platform Engineer", score=4.0,
                official_url="https://example.com/2")]
    text = digest.build_text(rows[:1], scanned=100, candidates=2, stats={"tracked": 3},
                             all_jobs=rows)
    assert "Title\tCompany\tEmployment type\tLocation\tRemote eligibility\tOfficial URL" in text
    assert "AWS DevOps Engineer" in text and "https://jobs.lever.co/zeta/apply1" in text
    assert "Platform Engineer" in text and "https://example.com/2" in text
    assert "3 seen" in text
