from __future__ import annotations

import re
from pathlib import Path

from .boards import ALL_TITLES
from .matcher import SKILL_GROUPS

_TITLE_RE = re.compile(
    r"\b(devops|site reliability|platform|cloud infrastructure|cloud operations|"
    r"release|ci/cd|software|backend|systems|infrastructure|security) "
    r"(?:engineer|architect)\b",
    re.I,
)
_YEARS_RE = re.compile(r"(\d{1,2})\s*\+\s*(?:years|yrs)|(\d{1,2})\s*(?:years|yrs)", re.I)
_DOMAIN_SIGNALS = {
    "cloud infrastructure": r"\b(cloud|aws|azure|gcp)\b",
    "DevOps": r"\bdevops\b",
    "CI/CD": r"\b(ci/cd|jenkins|release management)\b",
    "containers and orchestration": r"\b(docker|kubernetes|helm|eks)\b",
    "security": r"\b(devsecops|sast|dast|vulnerability|security)\b",
    "production support": r"\b(production support|incident management|root cause|rca)\b",
    "BFSI": r"\b(bfsi|banking|insurance|financial services)\b",
}


def extract_profile(resume_text: str) -> dict:
    text = resume_text.replace("\r\n", "\n").strip()
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    lowered = text.lower()

    name = next(
        (line for line in lines[:8]
         if 2 <= len(line.split()) <= 5 and not re.search(r"[@|]|[0-9]", line)),
        "",
    )

    current_title = ""
    for line in lines[:30]:
        match = _TITLE_RE.search(line)
        if match:
            current_title = match.group(0)
            break

    year_matches = _YEARS_RE.findall(text)
    years = max(
        (int(first or second) for first, second in year_matches),
        default=0,
    )

    core_skills = [
        label for label, pattern, _needles, _weight in SKILL_GROUPS
        if re.search(pattern, text, re.I)
    ]

    domains = [
        label for label, pattern in _DOMAIN_SIGNALS.items()
        if re.search(pattern, text, re.I)
    ]

    notable_projects = []
    for line in lines:
        if line.startswith(("•", "-", "*")) and re.search(
                r"\b(reduced|cut|improved|increased|eliminated|automated|"
                r"built|deployed|designed|delivered|migrated|prevented)\b",
                line, re.I):
            notable_projects.append(line.lstrip("•-* ").strip())
            if len(notable_projects) == 5:
                break

    education = ""
    in_education = False
    for line in lines:
        if re.match(r"^education\b", line, re.I):
            in_education = True
            continue
        if in_education and re.match(r"^[A-Z][A-Z &/-]+$", line):
            break
        if in_education:
            education = line
            break

    seniority = "mid"
    if re.search(r"\b(staff|principal|distinguished|fellow)\b", lowered):
        seniority = "staff"
    elif re.search(r"\b(senior|lead)\b", lowered) or years >= 8:
        seniority = "senior"
    elif years < 3:
        seniority = "junior"

    target_titles = [current_title] if current_title else []
    target_titles.extend(title for title in ALL_TITLES if title not in target_titles)

    return {
        "name": name,
        "current_title": current_title,
        "years_experience": years,
        "core_skills": core_skills,
        "domains": domains,
        "notable_projects": notable_projects,
        "education": education,
        "target_titles": target_titles,
        "seniority": seniority,
    }


def build_profile_from_resume(path: Path) -> dict:
    path = Path(path)
    if path.suffix.lower() == ".pdf":
        try:
            from pypdf import PdfReader
            from pypdf.errors import PdfReadError
        except ImportError as exc:
            raise ValueError("PDF profile extraction requires pypdf") from exc
        try:
            reader = PdfReader(str(path))
        except PdfReadError as exc:
            raise ValueError("resume PDF could not be read") from exc
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
    else:
        text = path.read_text(encoding="utf-8", errors="replace")
    return extract_profile(text)
