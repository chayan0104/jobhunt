"""Offline test fixtures for `python -m jobagent run --mock`.

Fictional companies, realistic postings. Covers: a strong match, a remote-India match, an
undated listing (Needs review), a GCP-only role, a US-only remote role, a manager role,
a stale posting, a frontend role, and a browser duplicate of an ATS listing.
"""

from __future__ import annotations

from datetime import date, timedelta

from jobagent.fetch import Job

_BFSI_EKS_JD = """Northwind Payments is hiring a Senior DevOps Engineer for our card-processing platform.
You will run AWS EKS clusters with Helm and Kubernetes, build Jenkins and GitHub Actions CI/CD pipelines,
and manage infrastructure with Terraform modules for VPC, IAM, RDS and S3. Observability uses Prometheus,
Grafana and CloudWatch. You will lead incident response, RCA and on-call rotations with Linux (RHEL) hosts.
Requirements: 5+ years of DevOps experience, strong AWS, Kubernetes, Terraform, Python or Bash scripting.
Experience in banking or payments is a plus. Individual contributor role. Permanent position."""

_INSURANCE_SECOPS_JD = """Contoso Insurance seeks a DevSecOps Engineer. Integrate SAST and DAST scanning
(SonarQube, Checkmarx, Fortify), software composition analysis with Black Duck, and container and IaC scanning
with Trivy and Checkov into Jenkins pipelines. Operate AWS workloads on EKS with Docker and Kubernetes.
Requirements: 4-7 years in DevOps or security engineering, Linux, Bash, OWASP awareness. Insurance domain preferred."""

_SRE_BANK_JD = """Fabrikam Bank is looking for a Site Reliability Engineer for digital banking services.
Own SLOs and SLIs, improve observability with Dynatrace and Prometheus, reduce toil with Python automation,
and run production support on AWS (EC2, EKS, CloudWatch). Hybrid schedule in Hyderabad.
Requirements: 4+ years of SRE or DevOps experience, Kubernetes, incident management and RCA."""

_GCP_JD = """Lumen Cloud is hiring a Platform Engineer to run our GKE clusters on Google Cloud Platform.
You will manage BigQuery pipelines, Cloud Run services and Terraform for GCP projects.
Requirements: 5+ years in platform engineering, deep GCP expertise, Kubernetes, Go or Python."""

_ACME_PLATFORM_JD = """Acme Insurance is hiring a Kubernetes Platform Engineer in Mumbai. Build internal developer
platforms on AWS with EKS, Helm, ArgoCD and Terraform. Requirements: 10+ years of experience in infrastructure,
strong leadership, and ability to set technical direction for a team of engineers."""

_STARK_CLOUD_JD = """Stark Labs seeks a Cloud Infrastructure Engineer to automate AWS landing zones with Terraform,
operate Kubernetes on EKS, and improve CI/CD with Jenkins. Requirements: 4-6 years of cloud infrastructure work."""

_RELEASE_JD = """Hooli Retail wants a Release Engineer to coordinate weekly releases with Jenkins, Bash scripts
and change management on RHEL servers. Requirements: 4+ years in release or DevOps engineering."""


def mock_jobs(today: date) -> list[Job]:
    d = lambda n: today - timedelta(days=n)  # noqa: E731 - tiny helper for readable fixtures
    northwind_url = "https://jobs.example.com/northwind/1001"
    return [
        Job(
            title="Senior DevOps Engineer (AWS EKS)",
            company="Northwind Payments",
            location="Bengaluru, Karnataka, India",
            url=northwind_url,
            source="greenhouse:northwind",
            posted=d(1),
            description=_BFSI_EKS_JD,
            requisition="1001",
        ),
        Job(
            title="DevSecOps Engineer",
            company="Contoso Insurance",
            location="Remote - India",
            url="https://jobs.example.com/contoso/2002",
            source="lever:contoso",
            posted=d(0),
            description=_INSURANCE_SECOPS_JD,
        ),
        Job(
            title="Site Reliability Engineer",
            company="Fabrikam Bank",
            location="Hyderabad, India (Hybrid)",
            url="https://jobs.example.com/fabrikam/3003",
            source="ashby:fabrikam",
            posted=d(2),
            description=_SRE_BANK_JD,
        ),
        Job(
            title="Kubernetes Platform Engineer",
            company="Acme Insurance",
            location="Mumbai, India",
            url="https://jobs.example.com/acme/4004",
            source="smartrecruiters:acme",
            posted=d(0),
            description=_ACME_PLATFORM_JD,
        ),
        Job(
            title="Cloud Infrastructure Engineer",
            company="Stark Labs",
            location="Chennai, India",
            url="https://jobs.example.com/stark/5005",
            source="greenhouse:stark",
            posted=None,  # undated -> Needs review
            description=_STARK_CLOUD_JD,
        ),
        Job(
            title="Platform Engineer - GCP",
            company="Lumen Cloud",
            location="Pune, India",
            url="https://jobs.example.com/lumen/6006",
            source="lever:lumen",
            posted=d(1),
            description=_GCP_JD,
        ),
        Job(
            title="DevOps Engineer",
            company="Initech",
            location="Remote - United States",
            url="https://jobs.example.com/initech/7007",
            source="greenhouse:initech",
            posted=d(0),
            description="Remote role open to candidates in the United States only. AWS, Terraform, Jenkins.",
        ),
        Job(
            title="Engineering Manager, DevOps",
            company="Umbrella Corp",
            location="Gurugram, India",
            url="https://jobs.example.com/umbrella/8008",
            source="ashby:umbrella",
            posted=d(0),
            description="Lead a team of engineers running AWS and Kubernetes. People manager role.",
        ),
        Job(
            title="Release Engineer",
            company="Hooli Retail",
            location="Noida, India",
            url="https://jobs.example.com/hooli/9009",
            source="greenhouse:hooli",
            posted=d(10),  # stale
            description=_RELEASE_JD,
        ),
        Job(
            title="Senior Frontend Engineer",
            company="Globex",
            location="Kolkata, India",
            url="https://jobs.example.com/globex/1010",
            source="greenhouse:globex",
            posted=d(0),
            description="React and TypeScript frontend work for our consumer app.",
        ),
        # Browser-research duplicate of the Northwind ATS listing (same URL, utm noise, different source).
        Job(
            title="Senior DevOps Engineer (AWS EKS)",
            company="Northwind Payments",
            location="Bengaluru, India",
            url=northwind_url + "?utm_source=linkedin&utm_medium=search",
            source="browser:linkedin",
            posted=d(1),
            description="",
            notes="Found on LinkedIn search: DevOps Engineer, India, past 2 days.",
        ),
    ]
