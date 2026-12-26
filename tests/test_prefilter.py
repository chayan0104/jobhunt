from datetime import timedelta

from jobagent.fetch import Job
from jobagent.prefilter import Prefilter


def make(today, title="DevOps Engineer", location="Bengaluru, India", days_ago=0, description="", posted="default"):
    posted_value = today - timedelta(days=days_ago) if posted == "default" else posted
    return Job(title=title, company="Acme", location=location, url=f"https://x.test/{title}-{location}",
               source="greenhouse:acme", posted=posted_value, description=description)


def test_keeps_target_title_in_india_posted_today(filters, today):
    verdict = Prefilter(filters, today).check(make(today))
    assert verdict.keep and not verdict.needs_review


def test_rejects_management_titles(filters, today):
    verdict = Prefilter(filters, today).check(make(today, title="Engineering Manager, DevOps"))
    assert not verdict.keep and "manager" in verdict.reason.lower()


def test_rejects_non_target_titles(filters, today):
    verdict = Prefilter(filters, today).check(make(today, title="Senior Frontend Engineer"))
    assert not verdict.keep and "no target family" in verdict.reason


def test_rejects_gcp_primary_without_aws(filters, today):
    job = make(today, title="Platform Engineer", description="Run GKE on Google Cloud. BigQuery and Terraform.")
    verdict = Prefilter(filters, today).check(job)
    assert not verdict.keep and "GCP-primary" in verdict.reason


def test_keeps_gcp_when_aws_also_mentioned(filters, today):
    job = make(today, title="Platform Engineer", description="Google Cloud and AWS EKS multi-cloud.")
    assert Prefilter(filters, today).check(job).keep


def test_rejects_remote_restricted_to_other_country(filters, today):
    job = make(today, location="Remote - United States")
    verdict = Prefilter(filters, today).check(job)
    assert not verdict.keep and "another country" in verdict.reason


def test_keeps_remote_india(filters, today):
    assert Prefilter(filters, today).check(make(today, location="Remote - India")).keep


def test_rejects_stale_posting(filters, today):
    verdict = Prefilter(filters, today).check(make(today, days_ago=10))
    assert not verdict.keep and "stale" in verdict.reason


def test_rejects_requirement_above_candidate_experience(filters, today):
    job = make(today, description="Minimum Qualifications: 7+ years of SRE experience.")
    verdict = Prefilter(filters, today, candidate_years=5).check(job)
    assert not verdict.keep and "asks 7+ years" in verdict.reason


def test_keeps_requirement_within_candidate_experience(filters, today):
    job = make(today, description="Minimum Qualifications: 4-6 years of DevOps experience.")
    assert Prefilter(filters, today, candidate_years=5).check(job).keep


def test_undated_is_kept_as_needs_review(filters, today):
    verdict = Prefilter(filters, today).check(make(today, posted=None))
    assert verdict.keep and verdict.needs_review


def test_rejects_location_outside_target(filters, today):
    verdict = Prefilter(filters, today).check(make(today, location="Austin, TX"))
    assert not verdict.keep and "location" in verdict.reason


def test_indiana_does_not_match_india(filters, today):
    verdict = Prefilter(filters, today).check(make(today, location="Indianapolis, IN"))
    assert not verdict.keep
