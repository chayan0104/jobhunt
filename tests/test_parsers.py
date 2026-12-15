"""Parsers + prefilter, run against the fixtures in their native ATS shapes.

No network, no API key. This is the suite that catches the two bugs that cost
me an evening each: Lever's epoch-milliseconds timestamps, and a bare `sde`
regex that silently matches nothing.
"""
from __future__ import annotations

import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from jobhunt import mock
from jobhunt.fetch import parse_ashby, parse_greenhouse, parse_lever, strip_html
from jobhunt.mock import fetch_all_mock
from jobhunt.prefilter import prefilter

CONFIG = yaml.safe_load((Path(__file__).resolve().parent.parent / "config.yaml")
                        .read_text(encoding="utf-8"))
FILTERS = CONFIG["filters"]


# ------------------------------------------------------------- strip_html ---

def test_strip_html_unescapes_twice():
    """Greenhouse ships HTML-entity-escaped HTML: unescape, strip, unescape."""
    raw = "&lt;p&gt;Go &amp;amp; Java&lt;/p&gt;"
    assert strip_html(raw) == "Go & Java"


def test_strip_html_turns_block_tags_into_newlines():
    out = strip_html("<p>One</p><p>Two</p><ul><li>a</li><li>b</li></ul>")
    assert "One" in out and "Two" in out and "a" in out and "b" in out
    assert "<" not in out


def test_strip_html_handles_none_and_empty():
    assert strip_html(None) == ""
    assert strip_html("") == ""


# ---------------------------------------------------------------- parsers ---

def test_greenhouse_maps_every_field():
    jobs = parse_greenhouse("acme-edge", "Acme Edge", mock.GREENHOUSE["acme-edge"])
    j = next(j for j in jobs if j.title.startswith("DevOps Engineer"))
    assert j.job_id == "greenhouse:acme-edge:5501001"
    assert j.ats == "greenhouse"
    assert j.company == "Acme Edge"
    assert j.location == "Bangalore, India"
    assert j.url.startswith("https://boards.greenhouse.io/")
    assert "delivery platform" in j.description


def test_lever_concatenates_description_lists_and_additional():
    """The requirements live in lists[], not descriptionPlain. Drop the
    concatenation and every Lever job looks unqualified."""
    jobs = parse_lever("quantstack", "QuantStack", mock.LEVER["quantstack"])
    j = next(j for j in jobs if j.title == "Platform Engineer (Kubernetes)")
    assert "managed Kubernetes platform" in j.description      # descriptionPlain
    assert "Requirements" in j.description              # lists[].text
    assert "4-6 years DevOps / platform experience" in j.description  # lists[].content
    assert "No take-home" in j.description              # additionalPlain


def test_lever_createdAt_is_epoch_milliseconds():
    """1.7e12 is milliseconds. Reading it as seconds dates the post to 1970
    and the freshness filter eats the whole board without a word."""
    two_days_ago = (datetime.now(timezone.utc) - timedelta(days=2)).date()
    jobs = parse_lever("quantstack", "QuantStack", mock.LEVER["quantstack"])
    j = next(j for j in jobs if j.title == "Platform Engineer (Kubernetes)")
    assert j.posted_at == two_days_ago.isoformat()


def test_ashby_skips_unlisted_drafts():
    jobs = parse_ashby("helioscale", "Helioscale", mock.ASHBY["helioscale"])
    assert all("unlisted" not in j.url for j in jobs)
    assert len(jobs) == 2   # 3 postings, one isListed: false


def test_ashby_reads_compensation_and_html_fallback():
    jobs = parse_ashby("helioscale", "Helioscale", mock.ASHBY["helioscale"])
    networking = next(j for j in jobs if j.title == "Cloud Infrastructure Engineer")
    assert networking.salary == "₹32L – ₹48L"
    ds = next(j for j in jobs if j.title == "Data Scientist, Growth")
    assert "Causal inference" in ds.description   # descriptionHtml fallback


def test_job_ids_are_globally_unique_and_namespaced():
    jobs = fetch_all_mock()
    ids = [j.job_id for j in jobs]
    assert len(ids) == len(set(ids))
    assert all(re.match(r"^(greenhouse|lever|ashby):[^:]+:.+$", i) for i in ids)


def test_parsers_take_decoded_json_not_a_response():
    """Parsers are pure: body in, list[Job] out. That is what makes --mock
    exercise the real code path instead of a second implementation."""
    assert parse_greenhouse("x", "X", {}) == []
    assert parse_lever("x", "X", []) == []
    assert parse_ashby("x", "X", {}) == []


# -------------------------------------------------------------- prefilter ---

@pytest.mark.parametrize("title", [
    "DevOps Engineer, Cloud Platform",
    "Senior DevOps Engineer",
    "DevSecOps Engineer",
    "Site Reliability Engineer, Core Infra",
    "Platform Engineer (Kubernetes)",
    "Cloud Infrastructure Engineer",
    "AWS DevOps Engineer",
    "Release Engineer",
])
def test_include_titles_match_real_titles(title):
    inc = FILTERS["include_titles"]
    assert any(re.search(p, title, re.I) for p in inc), title


def test_senior_is_included_but_staff_is_excluded():
    """At 5+ years (preferences.md) Senior DevOps is the target role, while
    Staff/Principal stay excluded. The generic kit excluded Senior for a
    2.5-year candidate; do not re-add that line."""
    inc, exc = FILTERS["include_titles"], FILTERS["exclude_titles"]
    assert any(re.search(p, "Senior DevOps Engineer", re.I) for p in inc)
    assert not any(re.search(p, "Senior DevOps Engineer", re.I) for p in exc)
    assert any(re.search(p, "Staff DevOps Engineer", re.I) for p in exc)


@pytest.mark.parametrize("title", [
    "Staff DevOps Engineer, Storage",         # too senior
    "Engineering Manager, Platform",          # management track
    "Backend Engineer (Go)",                  # app-dev, not DevOps
    "Software Engineer II, Distributed Systems",  # app-dev, not DevOps
    "Enterprise Account Executive",           # wrong function
    "Frontend Engineer, Design Systems",      # wrong discipline
    "Data Scientist, Growth",                 # wrong discipline
])
def test_junk_titles_are_rejected(title):
    inc, exc = FILTERS["include_titles"], FILTERS["exclude_titles"]
    included = any(re.search(p, title, re.I) for p in inc)
    excluded = any(re.search(p, title, re.I) for p in exc)
    assert excluded or not included, f"{title!r} would have survived"


def test_full_mock_funnel_keeps_only_the_five_real_matches():
    kept = prefilter(fetch_all_mock(), FILTERS)
    titles = sorted(j.title for j in kept)
    assert titles == [
        "Cloud Infrastructure Engineer",
        "DevOps Engineer, Cloud Platform",
        "Platform Engineer (Kubernetes)",
        "Site Reliability Engineer",
        "Site Reliability Engineer, Core Infra",
    ]


def test_stale_posting_is_dropped_by_freshness_gate():
    kept = prefilter(fetch_all_mock(), FILTERS)
    assert not any("Senior DevOps Engineer, Platform" == j.title for j in kept)


def test_wrong_city_dropped_but_remote_kept():
    kept = prefilter(fetch_all_mock(), FILTERS)
    assert not any("San Francisco" in (j.location or "") for j in kept)
    assert any("Remote" in (j.location or "") for j in kept)


def test_allow_remote_is_what_lets_an_out_of_region_remote_role_through():
    """"Remote (India)" already matches the `india` location, so it is the
    wrong fixture for this. Use a remote role that names no allowed city."""
    from jobhunt.fetch import Job
    remote = Job(job_id="lever:x:1", ats="lever", company="X",
                 title="DevOps Engineer", location="Remote - Global",
                 url="https://example.com", description="Go")

    kept_on = prefilter([remote], dict(FILTERS, allow_remote=True))
    kept_off = prefilter([remote], dict(FILTERS, allow_remote=False))

    assert len(kept_on) == 1
    assert kept_off == []


def test_gcp_only_roles_dropped_aws_and_cloud_agnostic_kept():
    """AWS-first gate (config filters.exclude_gcp_without_aws): GCP-primary
    roles with no AWS mention are dropped free, before any LLM call."""
    from jobhunt.fetch import Job

    def j(job_id, title, description="", required_skills=""):
        return Job(job_id=job_id, ats="lever", company="X", title=title,
                   location="Remote - India", url="https://example.com",
                   description=description, required_skills=required_skills)

    jobs = [
        j("1", "Site Reliability Engineer - GCP & Grafana",
          "hands-on GCP (Cloud Run, Firestore); Grafana"),          # GCP title+JD
        j("2", "Site Reliability Engineer",
          "2+ years GCP, GKE clusters", "Kubernetes; Terraform"),    # GCP in JD
        j("3", "Cloud Operations Engineer - GCP",
          "AWS and GCP cloud operations"),                           # AWS+GCP: kept
        j("4", "DevOps Engineer",
          "Jenkins CI/CD, Kubernetes, Linux; EKS clusters"),         # EKS = AWS: kept
        j("5", "DevOps Engineer",
          "Jenkins pipelines, Terraform, Linux/RHEL automation"),    # agnostic: kept
        j("6", "Platform Engineer",
          "Google Cloud Platform experience a plus; AWS required"),  # AWS present: kept
    ]
    kept = prefilter(jobs, dict(FILTERS, exclude_gcp_without_aws=True))
    assert [k.job_id for k in kept] == ["3", "4", "5", "6"]

    # The shipped config turns the gate on; an empty/absent flag leaves it off.
    assert FILTERS["exclude_gcp_without_aws"] is True
    assert len(prefilter(jobs, dict(FILTERS, exclude_gcp_without_aws=False))) == 6


def test_empty_filters_keep_everything():
    jobs = fetch_all_mock()
    assert len(prefilter(jobs, {})) == len(jobs)
