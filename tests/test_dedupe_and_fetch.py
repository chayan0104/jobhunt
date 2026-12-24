from datetime import date

from jobagent.dedupe import dedupe, jaccard, shingles
from jobagent.fetch import (
    Job,
    coerce_date,
    normalize_url,
    parse_ashby,
    parse_greenhouse,
    parse_lever,
    parse_smartrecruiters_list,
    strip_html,
)

JD = "We run AWS EKS clusters with Terraform and Jenkins pipelines for a bank. " * 5


def test_normalize_url_strips_tracking_and_www():
    a = normalize_url("https://www.Example.com/jobs/1/?utm_source=x&gh_src=y&lang=en")
    b = normalize_url("https://example.com/jobs/1?lang=en")
    assert a == b


def test_dedupe_same_url_across_sources():
    ats = Job(title="DevOps Engineer", company="Acme", location="Pune", url="https://a.test/j/1",
              source="greenhouse:acme", description=JD)
    browser = Job(title="DevOps Engineer", company="Acme", location="Pune, India",
                  url="https://a.test/j/1?utm_source=linkedin", source="browser:linkedin", description="")
    kept, dropped = dedupe([browser, ats])
    assert len(kept) == 1 and kept[0].source == "greenhouse:acme"
    assert dropped[0][2] == "same URL"


def test_dedupe_same_company_title_location_with_matching_description():
    a = Job(title="SRE", company="Acme", location="Pune, India", url="https://a.test/1", source="lever:acme", description=JD)
    b = Job(title="SRE", company="Acme", location="Pune, India", url="https://b.test/2", source="ashby:acme", description=JD + " ")
    kept, dropped = dedupe([a, b])
    assert len(kept) == 1 and dropped[0][2] == "description overlap"


def test_different_companies_are_not_duplicates():
    a = Job(title="SRE", company="Acme", location="Pune", url="https://a.test/1", source="lever:a", description=JD)
    b = Job(title="SRE", company="Globex", location="Pune", url="https://g.test/1", source="lever:g", description=JD)
    kept, dropped = dedupe([a, b])
    assert len(kept) == 2 and not dropped


def test_shingles_and_jaccard():
    assert jaccard(shingles("a b c d e f"), shingles("a b c d e f")) == 1.0
    assert jaccard(shingles("a b c d e f"), shingles("x y z")) == 0.0


def test_coerce_date_formats():
    assert coerce_date("2026-01-05") == date(2026, 1, 5)
    assert coerce_date("2026-01-05T10:00:00Z") == date(2026, 1, 5)
    assert coerce_date(1767571200000) == date(2026, 1, 5)
    assert coerce_date("") is None


def test_strip_html_handles_escaped_greenhouse_content():
    assert "Hello world" in strip_html("&lt;p&gt;Hello&lt;/p&gt;&lt;p&gt;world&lt;/p&gt;").replace("\n", " ")


def test_parse_greenhouse():
    payload = {"jobs": [{"id": 9, "title": "DevOps Engineer", "absolute_url": "https://boards.greenhouse.io/x/jobs/9",
                         "location": {"name": "Bengaluru, India"}, "first_published": "2026-01-09T08:00:00Z",
                         "content": "&lt;p&gt;AWS EKS&lt;/p&gt;"}]}
    jobs = parse_greenhouse(payload, "X", "x")
    assert jobs[0].location == "Bengaluru, India" and jobs[0].posted == date(2026, 1, 9)
    assert "AWS EKS" in jobs[0].description and jobs[0].source == "greenhouse:x"


def test_parse_lever():
    payload = [{"id": "abc", "text": "SRE", "hostedUrl": "https://jobs.lever.co/y/abc",
                "categories": {"location": "Remote - India", "allLocations": []},
                "createdAt": 1767916800000, "descriptionPlain": "Kubernetes work",
                "lists": [{"text": "Requirements", "content": "<li>Linux</li>"}]}]
    job = parse_lever(payload, "Y", "y")[0]
    assert job.location == "Remote - India" and "Linux" in job.description and job.posted is not None


def test_parse_ashby_skips_unlisted_and_joins_locations():
    payload = {"jobs": [
        {"id": "1", "title": "DevOps", "location": "Bengaluru", "secondaryLocations": [{"location": "Pune"}],
         "jobUrl": "https://jobs.ashbyhq.com/z/1", "publishedAt": "2026-01-09T00:00:00Z", "descriptionPlain": "AWS"},
        {"id": "2", "title": "Hidden", "isListed": False, "jobUrl": "https://x"},
    ]}
    jobs = parse_ashby(payload, "Z", "z")
    assert len(jobs) == 1 and jobs[0].location == "Bengaluru; Pune"


def test_parse_smartrecruiters_list():
    payload = {"content": [{"id": "77", "name": "DevOps Engineer", "releasedDate": "2026-01-08T00:00:00.000Z",
                            "location": {"city": "Chennai", "region": "TN", "country": "in", "remote": False}}]}
    job = parse_smartrecruiters_list(payload, "Experian", "Experian")[0]
    assert job.location == "Chennai, TN, in" and job.url.endswith("/Experian/77")
