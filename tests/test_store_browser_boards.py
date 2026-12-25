import csv
from datetime import date

import pytest

from jobagent.boards import collect_roles, family_for, generate_search_links, parse_target_roles
from jobagent.browser_search import _search_url
from jobagent.browser_source import latest_browser_csv, parse_posted, read_browser_csv
from jobagent.config import load_settings
from jobagent.fetch import Job
from jobagent.store import Store
from tests.conftest import TODAY


def _job(**kw) -> Job:
    base = dict(title="DevOps Engineer", company="Acme", location="Pune, India",
                url="https://acme.test/jobs/1", source="greenhouse:acme", description="AWS")
    base.update(kw)
    return Job(**base)


# --- store -----------------------------------------------------------------
def test_store_is_new_respects_run_id(tmp_path):
    store = Store(tmp_path / "seen.json")
    job = _job()
    assert store.is_new(job, "run-1")
    store.record_seen(job, "run-1", "shortlist")
    assert store.is_new(job, "run-1")  # re-running the same run is allowed
    assert not store.is_new(job, "run-2")  # later runs skip it


def test_mark_applied_and_is_applied_job(tmp_path):
    path = tmp_path / "seen.json"
    store = Store(path)
    job = _job()
    store.record_seen(job, "run-1", "shortlist")
    store.mark_applied(job.job_id, note="applied manually")
    store.save()
    reloaded = Store(path)
    assert reloaded.is_applied_job(_job(url="https://other.test/x", source="browser:x"))  # same company+title
    assert len(reloaded.applied) == 1


def test_mark_applied_unknown_job_raises(tmp_path):
    with pytest.raises(KeyError):
        Store(tmp_path / "seen.json").mark_applied("nope")


def test_in_memory_store_never_writes(tmp_path):
    store = Store(None)
    store.record_seen(_job(), "mock-1", "shortlist")
    store.save()
    assert not any(tmp_path.iterdir())


def test_corrupt_seen_json_is_not_overwritten(tmp_path):
    from jobagent.config import ConfigError

    bad = tmp_path / "seen.json"
    bad.write_text("{not json", encoding="utf-8")
    with pytest.raises(ConfigError):
        Store(bad)
    assert bad.read_text(encoding="utf-8") == "{not json"


def test_followups_list_old_applications(tmp_path):
    store = Store(tmp_path / "seen.json")
    job = _job()
    store.record_seen(job, "run-1", "shortlist")
    rec = store.mark_applied(job.job_id)
    rec["applied_at"] = "2025-12-01T00:00:00+00:00"
    assert store.followups(7, TODAY)


# --- browser CSV -----------------------------------------------------------
def test_parse_posted_relative_and_iso(today=TODAY):
    assert parse_posted("2 days ago", TODAY) == date(2026, 1, 8)
    assert parse_posted("Today", TODAY) == TODAY
    assert parse_posted("2026-01-09", TODAY) == date(2026, 1, 9)
    assert parse_posted("Needs review", TODAY) is None
    assert parse_posted("", TODAY) is None


def test_read_browser_csv_skips_already_applied_and_flags_review(tmp_path):
    path = tmp_path / "AI-Job-Hunt.csv"
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["Title", "Company", "Location", "URL", "Source", "Posted", "Notes"])
        w.writerow(["DevOps Engineer", "Acme", "Pune, India", "https://a.test/1", "LinkedIn", "1 day ago", "Good, fits"])
        w.writerow(["SRE", "Beta", "Remote - India", "https://b.test/2", "Naukri", "", "Needs review"])
        w.writerow(["Platform Engineer", "Gamma", "Chennai", "https://g.test/3", "Indeed", "today", "Already applied"])
    jobs, skipped = read_browser_csv(path, TODAY)
    assert len(jobs) == 2 and len(skipped) == 1
    assert jobs[0].source == "browser:linkedin" and jobs[0].posted == date(2026, 1, 9)
    assert jobs[1].needs_review is True and jobs[1].posted is None


def test_latest_browser_csv_picks_newest_run(tmp_path):
    for run in ["20260101-100000", "20260110-090000"]:
        (tmp_path / run).mkdir()
        (tmp_path / run / "AI-Job-Hunt.csv").write_text("Title,Company\n", encoding="utf-8")
    assert latest_browser_csv(tmp_path).parent.name == "20260110-090000"


# --- boards -----------------------------------------------------------------
PREFS = "- Target roles: DevOps Engineer, DevSecOps Engineer, Platform Engineer (AWS), Release Engineer.\n"


def test_parse_target_roles_keeps_parenthesised_names():
    roles = parse_target_roles(PREFS)
    assert "Platform Engineer (AWS)" in roles and "Release Engineer" in roles


def test_family_mapping():
    assert family_for("DevSecOps Engineer") == "devsecops"
    assert family_for("AWS DevOps Engineer") == "devops"
    assert family_for("Platform Engineer (AWS)") == "sre-platform"
    assert family_for("Cloud Operations Engineer") == "cloud-infra"


def test_collect_roles_dedupes_and_skips_senior_prefix():
    roles = collect_roles(PREFS, {"target_titles": ["devops engineer", "Senior DevOps Engineer", "EKS Engineer"]})
    names = [r for _, r in roles]
    assert names.count("DevOps Engineer") == 1 and "Senior DevOps Engineer" not in names and "EKS Engineer" in names


def test_generate_search_links_writes_file(project):
    settings = load_settings(project)
    path, spaces = generate_search_links(settings)
    text = path.read_text(encoding="utf-8")
    assert path.name == "search_links.md"
    assert "f_TPR=r172800" in text and "Space A - LinkedIn" in text and "| yes |" in text
    assert [sp.board for sp in spaces] == ["linkedin", "naukri", "foundit", "shine", "hirist", "indeed"]
    assert "Instahyre" not in text
    assert "Cutshort" not in text
    assert "Wellfound" not in text
    assert "Glassdoor" not in text


def test_board_search_uses_linkedin_guest_endpoint():
    url = _search_url(
        "linkedin",
        "https://www.linkedin.com/jobs/search/?keywords=DevOps%20Engineer&location=India&f_TPR=r172800",
    )
    assert "jobs-guest/jobs/api/seeMoreJobPostings/search" in url
    assert "keywords=DevOps+Engineer" in url
    assert "start=0" in url


def test_board_search_keeps_other_board_urls():
    url = "https://www.naukri.com/devops-engineer-jobs?experience=4"
    assert _search_url("naukri", url) == url
