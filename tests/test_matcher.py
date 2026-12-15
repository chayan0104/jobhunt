"""Deterministic matcher, SmartRecruiters adapter, two-phase hydration,
and the India-remote-in-JD rescue (2026-12-15 improvements). Offline only.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from jobhunt import matcher  # noqa: E402
from jobhunt.fetch import (Job, fetch_board, fetch_job_detail,  # noqa: E402
                           parse_greenhouse, parse_smartrecruiters)
from jobhunt.prefilter import india_remote_hint, prefilter, review_reasons  # noqa: E402

PROFILE = json.loads((ROOT / "profile.json").read_text(encoding="utf-8"))
FILTERS = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))["filters"]


def job(**kw) -> Job:
    base = dict(job_id="greenhouse:x:1", ats="greenhouse", company="X",
                title="DevOps Engineer", location="Bengaluru, India",
                url="https://example.com/1", posted_at="2026-12-14",
                description="AWS EKS Kubernetes Terraform Jenkins Docker CI/CD "
                            "Linux Helm Prometheus Grafana Trivy SonarQube")
    base.update(kw)
    return Job(**base)


# ---------------------------------------------------------------- matcher ---

def test_strong_profile_fit_scores_high_on_every_dimension():
    j = job(description="4+ years. AWS EKS, Kubernetes, Terraform, Jenkins CI/CD, "
                        "Docker, Helm, Linux/RHEL, Prometheus, Grafana, Trivy and "
                        "SonarQube in a banking (BFSI) environment.")
    breakdown, reason, gaps, matched = matcher.score_job(j, PROFILE)
    assert breakdown["core_skills"] >= 3.0
    assert breakdown["seniority_scope"] == 2.0
    assert breakdown["practical_fit"] == 1.0
    assert sum(breakdown.values()) >= 7.0
    assert "Kubernetes" in matched and "AWS" in matched


def test_synonyms_count_k8s_and_cicd_not_just_literal_profile_words():
    j = job(description="K8s clusters on AWS, CICD with Jenkins, IaC via Terraform.")
    _bd, _r, _g, matched = matcher.score_job(j, PROFILE)
    assert {"AWS", "Kubernetes", "CI/CD", "Terraform/IaC"} <= set(matched)


def test_staff_title_and_impossible_years_zero_out_seniority():
    staff = job(title="Staff DevOps Engineer", description="10+ years required")
    assert matcher.score_job(staff, PROFILE)[0]["seniority_scope"] == 0.0
    junior = job(title="Junior DevOps Engineer")
    assert matcher.score_job(junior, PROFILE)[0]["seniority_scope"] == 0.5


def test_unevidenced_technologies_become_gaps_not_points():
    j = job(description="Own our GitOps platform: Argo CD, GitHub Actions, "
                        "Ansible automation and Go services on GCP/GKE.")
    breakdown, _r, gaps, matched = matcher.score_job(j, PROFILE)
    assert "Ansible" in gaps and "GitHub Actions" in gaps
    assert "GCP" in gaps
    assert "Ansible" not in matched  # never credited: not in the profile


def test_generic_remote_without_india_evidence_scores_low_practical():
    j = job(location="Remote - United States",
            description="Terraform and Kubernetes, fully remote.")
    assert matcher.score_job(j, PROFILE)[0]["practical_fit"] == 0.4
    india = job(location="Remote", description="Remote role; candidates hired in "
                                                "India on our distributed team.")
    assert matcher.score_job(india, PROFILE)[0]["practical_fit"] == 0.9


def test_rank_jobs_orders_best_fit_first():
    weak = job(job_id="w", title="Cloud Engineer", location="Remote - Global",
               description="General IT support and ticket triage.")
    strong = job(job_id="s")
    ranked = matcher.rank_jobs([weak, strong], PROFILE)
    assert [j.job_id for j in ranked] == ["s", "w"]
    assert strong.score is None  # ranking must not burn the real score slot


def test_deterministic_screen_sets_full_rubric_in_place():
    j = job()
    matcher.deterministic_screen([j], PROFILE)
    assert set(j.score_breakdown) == {"core_skills", "relevant_experience",
                                      "seniority_scope", "practical_fit", "preferred"}
    assert 1.0 <= j.score <= 10.0
    assert j.reason.startswith("[deterministic]")


# --------------------------------------------------------- india rescue -----

def test_jd_india_remote_hint_rescues_bare_remote_location():
    j = job(location="Remote - Global",
            description="This is a remote-first role. Team members are based in "
                        "India and we hire remotely across Indian time zones.")
    assert india_remote_hint(j, FILTERS["locations"])
    # Even with allow_remote off, the JD evidence passes the location gate.
    assert prefilter([j], dict(FILTERS, allow_remote=False)) == [j]
    # ...and it is no longer flagged Needs-review for unstated country.
    assert not any("India" in r for r in review_reasons(j, FILTERS))


def test_office_boilerplate_does_not_trigger_india_hint():
    j = job(location="New York, NY",
            description="Join us: our offices span Bangalore, London and New York. "
                        "This on-site role is based in our Manhattan HQ.")
    assert not india_remote_hint(
        j, ["kolkata", "bengaluru", "hyderabad", "pune", "chennai", "mumbai"])


# ------------------------------------------------------- smartrecruiters ----

SR_PAGE = {"totalFound": 2, "content": [
    {"id": "111", "name": "Site Reliability Engineer",
     "company": {"identifier": "Freshworks"}, "releasedDate": "2026-12-13T00:00:00Z",
     "typeOfEmployment": {"label": "Full-time"},
     "location": {"fullLocation": "Bengaluru, India", "remote": False}},
    {"id": "222", "name": "Account Executive",
     "company": {"identifier": "Freshworks"}, "releasedDate": "2026-12-12T00:00:00Z",
     "location": {"fullLocation": "Boston, MA, United States"}},
]}


def test_smartrecruiters_list_parser_maps_light_fields():
    jobs = parse_smartrecruiters("freshworks", "Freshworks", SR_PAGE)
    assert len(jobs) == 2
    j = jobs[0]
    assert j.job_id == "smartrecruiters:freshworks:111"
    assert j.location == "Bengaluru, India"
    assert j.posted_at == "2026-12-13T00:00:00Z"
    assert j.description == ""  # light list: JD comes from the detail phase


class _Resp:
    def __init__(self, body, code=200):
        self._body, self.status_code = body, code

    def json(self):
        return self._body


class _FakeSession:
    def __init__(self, handler):
        self.handler, self.urls = handler, []

    def get(self, url, headers=None, timeout=None):
        self.urls.append(url)
        return self.handler(url)


def test_smartrecruiters_fetch_paginates_until_total_found():
    def handler(url):
        if "offset=0" in url:
            return _Resp({"totalFound": 2, "content": SR_PAGE["content"][:1]})
        return _Resp({"totalFound": 2, "content": SR_PAGE["content"][1:]})
    sess = _FakeSession(handler)
    jobs = fetch_board("smartrecruiters", "freshworks", "Freshworks", session=sess)
    assert [j.title for j in jobs] == ["Site Reliability Engineer", "Account Executive"]
    assert len(sess.urls) == 2


def test_smartrecruiters_detail_hydration_fills_description_and_urls():
    light = parse_smartrecruiters("freshworks", "Freshworks", SR_PAGE)[0]
    detail = {"postingUrl": "https://jobs.smartrecruiters.com/Freshworks/111",
              "applyUrl": "https://jobs.smartrecruiters.com/Freshworks/111/apply",
              "jobAd": {"sections": {
                  "jobDescription": {"text": "<p>Own <b>AWS EKS</b> clusters.</p>"},
                  "qualifications": {"text": "<p>4+ years Terraform/Jenkins.</p>"}}}}
    sess = _FakeSession(lambda url: _Resp(detail))
    fetch_job_detail(light, session=sess)
    assert "AWS EKS" in light.description and "Terraform" in light.description
    assert light.apply_url.endswith("/apply")


# ---------------------------------------------------- greenhouse two-phase --

def test_greenhouse_posted_at_prefers_first_published_over_updated_at():
    body = {"jobs": [{"id": 1, "title": "DevOps Engineer",
                      "absolute_url": "https://example.com/1",
                      "location": {"name": "Pune, India"},
                      "first_published": "2026-12-01T00:00:00-05:00",
                      "updated_at": "2026-12-14T00:00:00-05:00"}]}
    [j] = parse_greenhouse("x", "X", body)
    assert j.posted_at.startswith("2026-12-01")


def test_greenhouse_detail_fetch_populates_light_job():
    light = parse_greenhouse("acme", "Acme", {"jobs": [{
        "id": 42, "title": "DevOps Engineer", "absolute_url": "https://e/42",
        "location": {"name": "Pune, India"},
        "first_published": "2026-12-13T00:00:00-05:00"}]})[0]
    assert light.description == ""
    detail = {"id": 42, "title": "DevOps Engineer", "absolute_url": "https://e/42",
              "location": {"name": "Pune, India"},
              "content": "&lt;p&gt;EKS &amp;amp; Terraform&lt;/p&gt;"}
    sess = _FakeSession(lambda url: _Resp(detail))
    fetch_job_detail(light, session=sess)
    assert light.description == "EKS & Terraform"
    assert "/jobs/42" in sess.urls[0]


def test_lever_jobs_are_not_refetched_for_detail():
    j = job(ats="lever", job_id="lever:x:1", description="already full")
    class _Boom:
        def get(self, *a, **k):
            raise AssertionError("detail fetch must not hit the network for Lever")
    assert fetch_job_detail(j, session=_Boom()) is j


# ------------------------------------------------------------- dedupe perf --

def test_dedupe_of_a_full_board_fetch_is_not_quadratic():
    """Regression: pairwise dedupe over ~7,700 postings (canonical_url +
    _norm per pair) hung the run for 20+ minutes. Indexed buckets must
    chew through thousands of jobs in well under a second each batch."""
    import time
    from jobhunt.dedupe import dedupe
    jobs = [Job(job_id=f"greenhouse:c{i%35}:{i}", ats="greenhouse",
                company=f"Co{i % 35}", title=f"Engineer {i}",
                location="Remote - India", url=f"https://e.co/{i}",
                description="Terraform Kubernetes AWS pipelines")
            for i in range(3000)]
    # sprinkle exact cross-source duplicates (same URL, browser copy)
    jobs += [Job(job_id=f"browser:linkedin:J{i}", ats="browser:linkedin",
                 company="Co1", title="DevOps Engineer", location="Remote - India",
                 url=f"https://e.co/{i}", description="Terraform Kubernetes AWS pipelines")
             for i in range(0, 3000, 500)]
    t0 = time.time()
    unique, removed = dedupe(jobs)
    assert time.time() - t0 < 5.0
    assert removed == 6
    assert len(unique) == 3000


def test_light_jobs_with_empty_descriptions_do_not_merge_on_title():
    """Two-phase fetch lists GH/SR jobs without JD bodies. Distinct
    requisitions sharing company+title+location must survive dedupe until
    hydration gives the similarity guard real text to compare."""
    from jobhunt.dedupe import dedupe
    a = Job(job_id="greenhouse:stripe:1", ats="greenhouse", company="Stripe",
            title="DevOps Engineer", location="Remote - India",
            url="https://e.co/1", description="", requisition_id="REQ-1")
    b = Job(job_id="greenhouse:stripe:2", ats="greenhouse", company="Stripe",
            title="DevOps Engineer", location="Remote - India",
            url="https://e.co/2", description="", requisition_id="REQ-2")
    unique, removed = dedupe([a, b])
    assert removed == 0 and len(unique) == 2
    # Same canonical URL is still a hard-key merge even with no JD text.
    c = Job(job_id="browser:linkedin:J1", ats="browser:linkedin", company="Stripe",
            title="DevOps Engineer", location="Remote - India",
            url="https://e.co/1?utm_source=feed", description="x")
    unique, removed = dedupe([a, c])
    assert removed == 1 and len(unique) == 1


# ----------------------------------------------- anthropic empty-text guard --

def test_anthropic_empty_text_reply_becomes_llmerror(monkeypatch):
    from jobhunt import providers

    class _Msg:
        content = []          # reasoning model spent the budget thinking
        stop_reason = "max_tokens"

    class _Client:
        class messages:
            @staticmethod
            def create(**kw):
                return _Msg()

    p = providers.AnthropicProvider()
    monkeypatch.setattr(p, "_client", lambda: _Client())
    with pytest.raises(providers.LLMError, match="no text"):
        p.complete("m", "s", "u", 100)
