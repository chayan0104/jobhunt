"""Resume -> profile.json extraction (deterministic; no LLM needed).

The CV is the source of truth. `profile` merges extracted fields into any existing profile.json,
keeping hand-curated fields, and keeps a .bak copy of the previous file.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Any

from jobagent.boards import parse_target_roles

SKILL_VOCAB = [
    "AWS", "EKS", "Kubernetes", "Helm", "Docker", "Terraform", "Jenkins", "CI/CD", "Ansible",
    "GitLab CI", "GitHub Actions", "Linux", "RHEL", "Bash", "Python", "Groovy", "Java",
    "Prometheus", "Grafana", "Dynatrace", "CloudWatch", "Datadog", "SonarQube", "Checkmarx",
    "Fortify", "Black Duck", "Trivy", "Checkov", "SAST", "DAST", "SCA", "DevSecOps", "Oracle",
    "WebLogic", "JBoss", "Azure", "GCP", "Kafka", "Vault",
]
DOMAIN_VOCAB = ["BFSI", "banking", "insurance", "fintech", "cloud infrastructure", "DevOps", "SRE",
                "security", "production support", "containers and orchestration", "CI/CD"]
DEGREE_RE = re.compile(r"\b(B\.?Tech|B\.?E\.?|M\.?Tech|M\.?Sc|MBA|Bachelor|Master|University|Institute)\b", re.I)


def extract_text(path: Path) -> str:
    if path.suffix.lower() == ".pdf":
        from pypdf import PdfReader  # optional dependency, used only for PDF resumes

        reader = PdfReader(str(path))
        return "\n".join((page.extract_text() or "") for page in reader.pages)
    return path.read_text(encoding="utf-8")


def _clean(line: str) -> str:
    return re.sub(r"[#*_`]+", "", line).strip()


def build_profile(resume_text: str, prefs_text: str = "") -> dict[str, Any]:
    lines = [_clean(ln) for ln in resume_text.splitlines() if _clean(ln)]
    name = lines[0] if lines else ""
    current_title = ""
    for ln in lines[1:4]:
        if "|" not in ln and "@" not in ln and len(ln) < 60:
            current_title = ln
            break

    years = 0
    m = re.search(r"(\d+)\+?\s*years", resume_text, re.I)
    if m:
        years = int(m.group(1))

    text_low = resume_text.lower()
    skills = [s for s in SKILL_VOCAB if re.search(r"(?<![a-z])" + re.escape(s.lower()) + r"(?![a-z])", text_low)]
    domains = [d for d in DOMAIN_VOCAB if d.lower() in text_low]

    bullets = [_clean(ln).lstrip("•-* ").strip() for ln in resume_text.splitlines()]
    projects = [b[:200] for b in bullets if re.search(r"\d|%", b) and len(b) > 40][:6]

    education = next((ln for ln in lines if DEGREE_RE.search(ln)), "")
    targets = parse_target_roles(prefs_text) if prefs_text else []
    seniority = "mid" if 4 <= years <= 8 else ("senior" if years > 8 else "junior")

    return {
        "name": name,
        "current_title": current_title,
        "years_experience": years,
        "core_skills": skills,
        "domains": domains,
        "notable_projects": projects,
        "education": education,
        "target_titles": targets,
        "seniority": seniority,
    }


def merge_profile(existing: dict[str, Any], extracted: dict[str, Any]) -> dict[str, Any]:
    merged = dict(existing or {})
    for key, value in extracted.items():
        if value not in ("", [], None, 0):
            merged[key] = value
    return merged


def write_profile(path: Path, profile: dict[str, Any]) -> None:
    if path.is_file():
        shutil.copyfile(path, path.with_suffix(path.suffix + ".bak"))
    path.write_text(json.dumps(profile, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
