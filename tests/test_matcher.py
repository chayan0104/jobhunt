from jobagent.fetch import Job
from jobagent.matcher import required_years, score_job

PROFILE = {
    "name": "Test",
    "core_skills": ["AWS", "AWS EKS", "Kubernetes", "Terraform/IaC", "Jenkins", "Linux/RHEL"],
    "domains": ["BFSI", "DevOps"],
    "notable_projects": ["Deployed services on AWS EKS using Helm"],
    "years_experience": 5,
    "target_titles": ["DevOps Engineer", "Senior DevOps Engineer", "Site Reliability Engineer"],
}

STRONG_JD = (
    "Run AWS EKS with Helm and Kubernetes. Jenkins and GitHub Actions CI/CD. Terraform for VPC and IAM. "
    "Prometheus, Grafana and CloudWatch observability. Linux RHEL hosts, Bash and Python scripting. "
    "Incident response and RCA. Banking and insurance platform. 5+ years of experience. Individual contributor."
)


def test_strong_bfsi_match_scores_high():
    job = Job(title="Senior DevOps Engineer (AWS EKS)", company="Bank", location="Bengaluru, India",
              url="https://x.test/1", source="greenhouse:bank", description=STRONG_JD)
    result = score_job(job, PROFILE)
    assert result.score >= 8.5
    assert result.dims["domain"] == 10.0
    assert "aws" in " ".join(result.matched).lower()


def test_management_role_scores_lower_than_ic_role():
    ic = Job(title="DevOps Engineer", company="A", location="Pune, India", url="u1", source="x", description=STRONG_JD)
    mgr = Job(title="DevOps Engineer", company="B", location="Pune, India", url="u2", source="x",
              description=STRONG_JD + " You will be a people manager with direct reports.")
    assert score_job(mgr, PROFILE).score < score_job(ic, PROFILE).score
    assert score_job(mgr, PROFILE).dims["seniority"] == 3.0


def test_gap_reported_for_unknown_stack():
    job = Job(title="DevOps Engineer", company="C", location="Remote - India", url="u3", source="x",
              description="AWS and Ansible and Kafka. 4-8 years.")
    result = score_job(job, PROFILE)
    assert any("Ansible" in g for g in result.gaps)
    assert any("Kafka" in g for g in result.gaps)


def test_contract_roles_are_penalised():
    base = Job(title="DevOps Engineer", company="D", location="Pune, India", url="u4", source="x", description=STRONG_JD)
    contract = Job(title="DevOps Engineer (Contract)", company="D", location="Pune, India", url="u5", source="x",
                   description=STRONG_JD + " This is a contract role.")
    assert score_job(contract, PROFILE).score < score_job(base, PROFILE).score


def test_required_years_takes_lowest_ask():
    assert required_years("requires 4-8 years of experience") == 4
    assert required_years("10+ years in infrastructure") == 10
    assert required_years("no experience stated") is None


def test_seniority_uses_candidate_experience():
    job = Job(
        title="Senior Site Reliability Engineer",
        company="Cisco",
        location="Bengaluru",
        url="u7",
        source="linkedin",
        description="Minimum Qualifications: 7+ years of SRE experience.",
    )
    result = score_job(job, PROFILE)
    assert result.dims["seniority"] == 6.0
    assert "asks 7+ years" in result.gaps[0]


def test_scores_stay_in_range():
    job = Job(title="DevOps", company="E", location="", url="u6", source="x", description=STRONG_JD * 3)
    assert 0.0 <= score_job(job, PROFILE).score <= 10.0
