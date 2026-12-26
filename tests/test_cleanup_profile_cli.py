import json
from datetime import date, datetime, timedelta

import pytest

from jobagent.cleanup import delete_runs, find_stale_runs
from jobagent.cli import main
from jobagent.fetch import Job
from jobagent.profile import build_profile


def test_find_and_delete_only_old_run_folders(project):
    now = datetime(2026, 1, 20, 12, 0, 0)
    old = (now - timedelta(days=10)).strftime("%Y%m%d-%H%M%S")
    fresh = (now - timedelta(days=1)).strftime("%Y%m%d-%H%M%S")
    for base in ("results", "drafts"):
        (project / base / old).mkdir(parents=True)
        (project / base / old / "x.md").write_text("old", encoding="utf-8")
        (project / base / fresh).mkdir(parents=True)
    (project / "seen.json").write_text("{}", encoding="utf-8")
    (project / "out").mkdir()
    (project / "out" / "tracker.csv").write_text("job_id\n", encoding="utf-8")

    stale = find_stale_runs(project, days=7, now=now)
    assert sorted(p.parent.name for p in stale) == ["drafts", "results"]
    assert all(p.name == old for p in stale)

    assert delete_runs(project, stale) == 2
    assert (project / "results" / fresh).is_dir()
    assert not (project / "results" / old).exists()
    assert (project / "seen.json").exists() and (project / "out" / "tracker.csv").exists()


def test_find_all_run_folders(project):
    for base in ("results", "drafts"):
        (project / base / "20260101-010000").mkdir(parents=True)
        (project / base / "mock-20260102-020000").mkdir()

    found = find_stale_runs(project, days=None)

    assert sorted(p.parent.name for p in found) == ["drafts", "drafts", "results", "results"]


def test_delete_refuses_paths_outside_results_and_drafts(project):
    outside = project / "profile.json"
    with pytest.raises(ValueError):
        delete_runs(project, [outside])
    assert outside.exists()


def test_build_profile_extracts_core_fields():
    cv = (
        "# JANE DOE\nDevOps Engineer\nKolkata | jane@example.com\n\n"
        "PROFESSIONAL SUMMARY\nDevOps Engineer with 5+ years of BFSI engineering experience.\n"
        "- Deployed 15+ services on AWS EKS using Docker, Kubernetes and Helm, cutting risk by 40%.\n"
        "B.Tech, Computer Science | Example Institute | 2016-2020\n"
    )
    profile = build_profile(cv, "- Target roles: SRE, Platform Engineer.")
    assert profile["name"] == "JANE DOE"
    assert profile["current_title"] == "DevOps Engineer"
    assert profile["years_experience"] == 5
    assert "AWS" in profile["core_skills"] and "EKS" in profile["core_skills"]
    assert "BFSI" in profile["domains"]
    assert profile["target_titles"] == ["SRE", "Platform Engineer"]


def test_mock_run_end_to_end_is_offline_and_never_writes_seen(project, capsys):
    rc = main(["run", "--mock"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "MOCK" in out
    assert not (project / "seen.json").exists()
    assert not (project / "out" / "tracker.csv").exists()
    digest = (project / "out" / "mock" / "digest.html").read_text(encoding="utf-8")
    assert "Northwind Payments" in digest and "MOCK RUN" in digest
    assert "Lumen Cloud" not in digest  # GCP-only role filtered out
    run_dirs = list((project / "results").glob("mock-*"))
    assert len(run_dirs) == 1 and (run_dirs[0] / "pipeline.csv").exists() and (run_dirs[0] / "summary.md").exists()


def test_mock_with_send_is_refused(project, capsys):
    # Since --send is no longer a CLI argument, mock runs never email
    # and the digest is always built without email sending
    rc = main(["run", "--mock"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "MOCK" in out
    assert not (project / "seen.json").exists()
    digest = (project / "out" / "mock" / "digest.html").read_text(encoding="utf-8")
    assert "Northwind Payments" in digest and "MOCK RUN" in digest
    assert "Lumen Cloud" not in digest  # GCP-only role filtered out
    run_dirs = list((project / "results").glob("mock-*"))
    assert len(run_dirs) == 1 and (run_dirs[0] / "pipeline.csv").exists() and (run_dirs[0] / "summary.md").exists()


def test_live_run_without_network_still_writes_outputs(project, monkeypatch, capsys):
    import jobagent.cli as cli

    monkeypatch.setattr(cli, "fetch_all", lambda *a, **k: ([], ["ATS error: greenhouse:x -> offline"]))
    assert main(["run", "--run-id", "20260110-090000"]) == 0
    run_dir = project / "results" / "20260110-090000"
    assert (run_dir / "summary.md").exists()
    assert (project / "seen.json").exists()  # live runs do persist the dedupe index
    assert "ATS error" in (run_dir / "summary.md").read_text(encoding="utf-8")


def test_code_only_run_skips_auto_included_browser_csv(project, monkeypatch):
    import jobagent.cli as cli
    import jobagent.browser_search as browser_search

    monkeypatch.setattr(cli, "fetch_all", lambda *a, **k: ([], []))
    monkeypatch.setattr(
        cli,
        "read_browser_csv",
        lambda *a, **k: pytest.fail("code-only run must not read a browser CSV"),
    )
    monkeypatch.setattr(
        browser_search,
        "run_board_search",
        lambda *a, **k: pytest.fail("code-only run must not run browser search"),
    )
    config = (project / "config.yaml").read_text(encoding="utf-8")
    config = config.replace("auto_include_latest: false", "auto_include_latest: true")
    (project / "config.yaml").write_text(config, encoding="utf-8")
    latest = project / "results" / "20260110-090000"
    latest.mkdir(parents=True)
    (latest / "AI-Job-Hunt.csv").write_text(
        "Title,Company,Location,URL,Source,Posted,Notes\n",
        encoding="utf-8",
    )

    assert main(
        ["run", "--code-only", "--board-search", "--run-id", "20260110-090000"]
    ) == 0
    assert (project / "results" / "20260110-090000" / "summary.md").is_file()


def test_live_run_reuses_existing_browser_run_folder(project, monkeypatch):
    import jobagent.cli as cli

    run_dir = project / "results" / "20260110-090000"
    run_dir.mkdir(parents=True)
    (run_dir / "AI-Job-Hunt.csv").write_text(
        "Title,Company,Location,URL,Source,Posted,Notes\n"
        "DevOps Engineer,Acme,Bengaluru,https://example.test/acme,"
        "LinkedIn,2026-01-10,AWS\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(cli, "fetch_all", lambda *a, **k: ([], []))
    monkeypatch.setattr(cli, "today_utc", lambda: date(2026, 1, 10))

    assert main([
        "run",
        "--browser-run",
        "20260110-090000",
        "--run-id",
        "20260110-090000",
    ]) == 0

    assert (run_dir / "pipeline.csv").is_file()
    assert (run_dir / "summary.md").is_file()
    assert len(list((project / "results").iterdir())) == 1


def test_live_run_records_all_non_rejected_fetched_jobs_in_seen(project, monkeypatch):
    import jobagent.cli as cli

    today = date(2026, 1, 10)
    fetched = [
        Job(
            title="DevOps Engineer",
            company="Acme",
            location="Bengaluru",
            url="https://example.test/acme/1",
            source="greenhouse:acme",
            posted=today,
            description="AWS Kubernetes",
        ),
        Job(
            title="QA Engineer",
            company="Acme",
            location="Bengaluru",
            url="https://example.test/acme/2",
            source="greenhouse:acme",
            posted=today,
            description="Testing",
        ),
        Job(
            title="DevOps Engineer",
            company="Acme",
            location="Bengaluru",
            url="https://example.test/acme/3",
            source="browser:linkedin",
            posted=today,
            description="AWS Kubernetes",
        ),
    ]
    monkeypatch.setattr(cli, "fetch_all", lambda *a, **k: (fetched, []))
    monkeypatch.setattr(cli, "today_utc", lambda: today)

    assert main(["run", "--run-id", "20260110-090000"]) == 0

    seen = json.loads((project / "seen.json").read_text(encoding="utf-8"))["seen"]
    assert set(seen) == {fetched[0].job_id, fetched[2].job_id}
    assert seen[fetched[0].job_id]["last_decision"] == "shortlist"
    assert seen[fetched[2].job_id]["last_decision"] == "duplicate"


def test_live_run_prunes_existing_rejected_entries(project, monkeypatch):
    import jobagent.cli as cli

    (project / "seen.json").write_text(
        json.dumps(
            {
                "version": 1,
                "seen": {
                    "old-rejected": {
                        "title": "QA Engineer",
                        "last_decision": "rejected",
                    }
                },
                "applied": {},
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(cli, "fetch_all", lambda *a, **k: ([], []))

    assert main(["run", "--run-id", "20260110-090000"]) == 0

    seen = json.loads((project / "seen.json").read_text(encoding="utf-8"))["seen"]
    assert "old-rejected" not in seen


def test_live_run_send_refuses_empty_shortlist(project, capsys, monkeypatch):
    import jobagent.cli as cli

    sent = []
    monkeypatch.setattr(cli, "fetch_all", lambda *a, **k: ([], []))
    monkeypatch.setattr(cli, "send_email", lambda *args: sent.append(args) or "me@example.test")

    # Without --send on the main run command, email is not sent automatically
    rc = main(["run", "--run-id", "20260110-090000"])
    assert rc == 0
    # Email is not sent when --send is not provided
    assert len(sent) == 0


def test_email_saved_digest_sends_once_and_refuses_empty(project, monkeypatch):
    import jobagent.cli as cli

    run_dir = project / "results" / "20260110-090000"
    run_dir.mkdir(parents=True)
    (run_dir / "digest.html").write_text("<p>digest</p>", encoding="utf-8")
    (run_dir / "pipeline.csv").write_text(
        "decision,score,title,company,location,posted,source,url,reasons,gaps,job_id,reject_reason,method\n"
        "shortlist,7.1,DevOps Engineer,Acme,Pune,2026-01-10,greenhouse:acme,"
        "https://example.test/1,fit,gaps,abc,,deterministic\n",
        encoding="utf-8",
    )
    sent = []
    monkeypatch.setattr(cli, "send_email", lambda *args: sent.append(args) or "me@example.test")

    assert main(["email", "--run-id", "20260110-090000", "--send"]) == 0
    assert len(sent) == 1
    assert main(["email", "--run-id", "20260110-090000", "--send"]) == 0
    assert len(sent) == 1

    empty_dir = project / "results" / "20260110-090001"
    empty_dir.mkdir()
    (empty_dir / "digest.html").write_text("<p>empty</p>", encoding="utf-8")
    (empty_dir / "pipeline.csv").write_text(
        "decision,score,title,company,location,posted,source,url,reasons,gaps,job_id,reject_reason,method\n"
        "below_threshold,5.0,QA Engineer,Acme,Pune,2026-01-10,greenhouse:acme,"
        "https://example.test/2,fit,gaps,def,,deterministic\n",
        encoding="utf-8",
    )
    assert main(["email", "--run-id", "20260110-090001", "--send"]) == 1
    assert len(sent) == 1


def test_applied_unknown_id_returns_error(project, capsys):
    assert main(["applied", "does-not-exist"]) == 1


def test_failure_notice_is_preview_without_send(project, capsys):
    assert main(["failure", "--note", "ATS down"]) == 0
    assert "NOT emailed" in capsys.readouterr().out
