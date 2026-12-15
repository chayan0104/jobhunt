"""Improvements: constraint-aware screening and applied-jobs follow-ups."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from jobhunt import llm  # noqa: E402
from jobhunt.fetch import Job  # noqa: E402
from jobhunt.providers import Provider  # noqa: E402
from jobhunt.store import Store  # noqa: E402


class _Stub(Provider):
    name = "stub"

    def __init__(self, reply="[]"):
        self.reply = reply
        self.calls = []

    def complete(self, model, system, user, max_tokens, json_mode=False):
        self.calls.append(user)
        return self.reply


def _job():
    return Job(job_id="greenhouse:x:1", ats="greenhouse", company="X",
               title="DevOps Engineer", location="Remote - India",
               url="https://example.com/1", description="Kubernetes")


def test_screen_injects_explicit_constraints_into_prompt():
    stub = _Stub()
    llm.screen([_job()], {"core_skills": ["Kubernetes"]}, provider=stub, model="m",
               constraints={"remote_eligibility": "India",
                            "seniority": "mid-level IC; Staff is a mismatch"})
    assert "HARD CONSTRAINTS" in stub.calls[0]
    assert "India" in stub.calls[0] and "Staff is a mismatch" in stub.calls[0]


def test_screen_honours_profile_constraint_keys_and_explicit_wins():
    stub = _Stub()
    profile = {"core_skills": ["Kubernetes"], "remote_eligibility": "PROFILEONLYLAND"}
    llm.screen([_job()], profile, provider=stub, model="m")
    assert "PROFILEONLYLAND" in stub.calls[0]

    stub2 = _Stub()
    llm.screen([_job()], profile, provider=stub2, model="m",
               constraints={"remote_eligibility": "EXPLICITLAND"})
    head = stub2.calls[0].split("CANDIDATE PROFILE:")[0]  # constraints section only
    assert "EXPLICITLAND" in head
    assert "PROFILEONLYLAND" not in head  # explicit constraints win over profile keys


def test_screen_without_constraints_keeps_old_prompt_shape():
    stub = _Stub()
    llm.screen([_job()], {"core_skills": ["Kubernetes"]}, provider=stub, model="m")
    assert "HARD CONSTRAINTS" not in stub.calls[0]
    assert stub.calls[0].startswith("CANDIDATE PROFILE:")


def test_followups_surface_quiet_applications(tmp_path):
    store = Store(tmp_path / "seen.json")
    applied = Job(job_id="lever:zeta:1", ats="lever", company="Zeta",
                  title="SRE II", location="Mumbai", url="https://example.com/1",
                  description="EKS")
    waiting = Job(job_id="lever:zeta:2", ats="lever", company="Zeta",
                  title="DevOps Engineer", location="Mumbai",
                  url="https://example.com/2", description="EKS")
    store.record([applied, waiting], emailed=False)
    assert store.mark_applied(applied.job_id)
    ten_days_ago = (datetime.now(timezone.utc) - timedelta(days=10)).isoformat(timespec="seconds")
    store.data[applied.job_id]["applied_on"] = ten_days_ago
    store.save()

    due = store.followups(min_days=7)
    assert [d["job_id"] for d in due] == [applied.job_id]
    assert due[0]["days_since"] >= 10
    assert store.followups(min_days=30) == []
    assert all(d["job_id"] != waiting.job_id for d in store.followups(min_days=0))
    # round-trips through disk
    assert Store(tmp_path / "seen.json").followups(min_days=7)[0]["company"] == "Zeta"


def test_only_applied_jobs_are_suppressed_not_seen_ones(tmp_path):
    """No seen concept: being recorded/emailed never hides a job from the
    next run; only an explicit `applied` mark does."""
    store = Store(tmp_path / "seen.json")
    a = Job(job_id="lever:z:1", ats="lever", company="Zeta", title="SRE",
            location="Mumbai", url="https://e/1", description="x")
    b = Job(job_id="lever:z:2", ats="lever", company="Zeta", title="DevOps",
            location="Mumbai", url="https://e/2", description="x")
    store.record([a, b], emailed=True)
    store.mark_applied(a.job_id)
    fresh = [j for j in [a, b] if not store.is_applied(j.job_id)]
    assert [j.job_id for j in fresh] == [b.job_id]  # seen-but-not-applied b still surfaces


def test_applied_job_matched_across_sources_not_just_by_id(tmp_path):
    """Applied via the ATS listing, the same opening must not resurface via
    a board copy (different job_id and URL) — matched by canonical URL,
    requisition id, or company + level-stripped title + location."""
    store = Store(tmp_path / "seen.json")
    ats = Job(job_id="greenhouse:groww:123", ats="greenhouse", company="Groww",
              title="Senior DevOps Engineer", location="Remote - India",
              url="https://boards.greenhouse.io/groww/jobs/123?utm_source=x",
              description="x", requisition_id="123")
    store.record([ats], emailed=True)
    store.mark_applied(ats.job_id)

    def board(**kw):
        base = dict(job_id="browser:linkedin:J001", ats="browser:linkedin",
                    company="Groww", title="DevOps Engineer",
                    location="India (Remote)", url="https://www.linkedin.com/jobs/view/999",
                    description="x")
        base.update(kw)
        return Job(**base)

    # same company, level-wording differs, location wording differs -> applied
    assert store.is_applied_job(board())
    # canonical URL match (tracking params differ, board URL in source_urls)
    assert store.is_applied_job(board(
        job_id="browser:naukri:J002", company="Other Co", title="Other Role",
        location="Pune", url="https://www.naukri.com/job/1",
        source_urls=["https://boards.greenhouse.io/groww/jobs/123"]))
    # requisition match under a different title wording
    assert store.is_applied_job(board(title="Cloud Engineer", requisition_id="123"))
    # a different role at the same company is NOT suppressed
    assert not store.is_applied_job(board(title="Platform Engineer"))
    # same title at a different company is NOT suppressed
    assert not store.is_applied_job(board(company="Zeta"))
    # placeholder requisition ids never match ("Not stated" rows)
    assert not store.is_applied_job(board(
        company="Zeta", title="DevOps Engineer", requisition_id="Not stated"))
    # seen-but-not-applied never suppresses, even on a fuzzy match: record a
    # new job, do not mark it, and its board copy still surfaces.
    other = Job(job_id="lever:zeta:9", ats="lever", company="Zeta",
                title="DevOps Engineer", location="Remote - India",
                url="https://jobs.lever.co/zeta/9", description="x")
    store.record([other], emailed=True)
    assert not store.is_applied_job(board(company="Zeta"))


def test_mark_applied_flags_every_tracked_copy(tmp_path):
    store = Store(tmp_path / "seen.json")
    a = Job(job_id="greenhouse:groww:1", ats="greenhouse", company="Groww",
            title="DevOps Engineer", location="Remote - India",
            url="https://boards.greenhouse.io/groww/jobs/1", description="x")
    b = Job(job_id="browser:linkedin:J001", ats="browser:linkedin", company="Groww",
            title="Senior DevOps Engineer", location="India (Remote)",
            url="https://www.linkedin.com/jobs/view/55", description="x")
    store.record([a, b], emailed=False)
    assert store.mark_applied(a.job_id)
    assert store.data[a.job_id]["applied"] and store.data[b.job_id]["applied"]
    assert store.data[b.job_id]["applied_on"]


def test_resolve_honours_provider_model_env(monkeypatch):
    """ANTHROPIC_MODEL (the .env template style) must beat the built-in
    default, and stage vars (SCREEN_MODEL) must beat it."""
    from jobhunt import providers
    for k in ("LLM_PROVIDER", "SCREEN_PROVIDER", "DRAFT_PROVIDER", "SCREEN_MODEL",
              "DRAFT_MODEL", "ANTHROPIC_MODEL"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    monkeypatch.setenv("ANTHROPIC_MODEL", "some-gateway-model")
    _, model = providers.resolve("screen")
    assert model == "some-gateway-model"
    monkeypatch.setenv("SCREEN_MODEL", "stage-model")
    _, model = providers.resolve("screen")
    assert model == "stage-model"          # stage wins over provider
    _, draft_model = providers.resolve("draft")
    assert draft_model == "some-gateway-model"


def test_anthropic_sdk_errors_become_llmerror(monkeypatch):
    """A DNS/transport failure must surface as LLMError (which screening
    handles per-batch), not crash the run with a raw SDK exception."""
    import pytest
    from jobhunt import providers

    class Boom:
        class messages:
            @staticmethod
            def create(**kw):
                raise ConnectionError("getaddrinfo failed")

    p = providers.AnthropicProvider()
    monkeypatch.setattr(p, "_client", lambda: Boom())
    with pytest.raises(providers.LLMError, match="anthropic request failed"):
        p.complete("m", "s", "u", 100)


def test_draft_prompt_asks_for_150_220_word_cover():
    assert "150-220 words" in llm.DRAFT_SYSTEM
