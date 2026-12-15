"""Job-board search plan: every signed-in board, every title family, one Space each.

The ATS pipeline (fetch.py) only sees companies with a public Greenhouse /
Lever / Ashby board — about two dozen companies. Most Indian DevOps hiring
happens on LinkedIn, Naukri, Foundit, Shine and Instahyre behind a signed-in
browser session, so broad results need a *plan* for that browser work:

  * one targeted search per title family per available board (the minimum in
    preferences.md) before any board gets extra time,
  * ready-made search URLs with the past-month / freshest / 4-to-8-years
    filters baked in,
  * the 100 target companies from targets.md, sliced into the run-plan
    sections (Priority 1 BFSI first, then GCCs, product, IT services).

This module is pure and offline: it builds URLs and parses targets.md. It
never fetches a board itself — LinkedIn/Naukri/etc. need the ego(lite)
browser session (see .claude/skills/jobhunt-research). The Python pipeline
consumes the CSV that browser run writes via `python -m jobhunt run
--browser-csv ...` / `--browser-latest`.
"""
from __future__ import annotations

import re
import urllib.parse
from dataclasses import dataclass, field

# Title families from preferences.md. Every available board gets at least one
# search per family before extra time is spent anywhere.
TITLE_FAMILIES: dict[str, list[str]] = {
    "devops": ["DevOps Engineer", "AWS DevOps Engineer", "Release Engineer",
               "CI/CD Engineer"],
    "devsecops": ["DevSecOps Engineer"],
    "sre-platform": ["Site Reliability Engineer", "Platform Engineer"],
    "cloud-infra": ["Cloud Infrastructure Engineer", "Cloud Operations Engineer"],
}

ALL_TITLES = [t for titles in TITLE_FAMILIES.values() for t in titles]

# Cities from preferences.md (Remote-India is the default breadth search).
TARGET_CITIES = ["Kolkata", "Bengaluru", "Hyderabad", "Pune", "Chennai",
                 "Mumbai", "Gurugram"]

# Board defaults mirror preferences.md "Job boards". config.yaml `boards:`
# overrides signed_in / try_once per board; anything not signed in (and not
# try-once) is listed in the plan as skipped, never silently searched.
BOARD_DEFAULTS: dict[str, dict] = {
    "linkedin":  {"label": "LinkedIn", "space": "A", "signed_in": True,
                  "note": "Remote + Hybrid, past 14 days. No salary filter "
                          "(most Indian listings publish none)."},
    "naukri":    {"label": "Naukri", "space": "E", "signed_in": True,
                  "note": "Experience 4-8 years, freshest first."},
    "foundit":   {"label": "Foundit", "space": "B", "signed_in": True,
                  "note": "Experience 4-8 years, freshest first."},
    "shine":     {"label": "Shine", "space": "C", "signed_in": True,
                  "note": "Experience 4-8 years, freshest first."},
    "instahyre": {"label": "Instahyre", "space": "D", "signed_in": True,
                  "note": "Check matched/recommended first, then title searches."},
    "indeed":    {"label": "Indeed", "space": "G", "signed_in": False, "try_once": True,
                  "note": "Try once; skip + report on Cloudflare/CAPTCHA."},
    "cutshort":  {"label": "Cutshort", "space": "F", "signed_in": False,
                  "note": "Optional: only if signed in."},
    "wellfound": {"label": "Wellfound", "space": "F", "signed_in": False,
                  "note": "Optional: only if signed in."},
    "hirist":    {"label": "Hirist", "space": "F", "signed_in": False,
                  "note": "Optional: only if signed in."},
    "glassdoor": {"label": "Glassdoor India", "space": "F", "signed_in": False,
                  "note": "Optional: only if signed in."},
}


def _slug(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")


def _q(text: str) -> str:
    return urllib.parse.quote_plus(text)


def _enc(text: str) -> str:
    return urllib.parse.quote(text, safe="")


def search_url(board: str, title: str, location: str = "India",
               experience: tuple[int, int] = (4, 8)) -> str:
    """Ready-made search URL for one board/title. Starting points only —
    board URL formats change; the browser skill falls back to the site's own
    search form if one of these stops working."""
    lo, hi = experience
    if board == "linkedin":
        return (f"https://www.linkedin.com/jobs/search/?keywords={_enc(title)}"
                f"&location={_enc(location)}&f_TPR=r1209600")  # past 14 days
    if board == "indeed":
        return (f"https://in.indeed.com/jobs?q={_enc(title)}"
                f"&l={_enc(location)}&fromage=14")
    if board == "foundit":
        return (f"https://www.foundit.in/srp/results?query={_q(title)}"
                f"&experienceRanges={lo}~{hi}")
    if board == "naukri":
        return f"https://www.naukri.com/{_slug(title)}-jobs?experience={lo}"
    if board == "shine":
        return f"https://www.shine.com/job-search/{_slug(title)}-jobs"
    if board == "instahyre":
        return "https://www.instahyre.com/search-jobs/"
    if board == "cutshort":
        return "https://cutshort.io/jobs"
    if board == "wellfound":
        return f"https://wellfound.com/jobs?query={_q(title)}"
    if board == "hirist":
        return f"https://www.hirist.tech/search/{_q(title)}"
    if board == "glassdoor":
        return f"https://www.glassdoor.co.in/Job/jobs.htm?sc.keyword={_q(title)}"
    raise ValueError(f"unknown board {board!r}; pick one of {', '.join(BOARD_DEFAULTS)}")


@dataclass
class SearchStep:
    space: str
    source: str            # board key, e.g. "linkedin"
    label: str
    title_family: str
    title: str
    location: str
    url: str
    action: str            # search | matched | try_once | skipped_not_signed_in
    note: str


@dataclass
class SearchPlan:
    steps: list[SearchStep] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)  # "unless signed in" boards

    def by_source(self) -> dict[str, list[SearchStep]]:
        out: dict[str, list[SearchStep]] = {}
        for s in self.steps:
            out.setdefault(s.label, []).append(s)
        return out


def boards_from_config(cfg: dict) -> dict[str, dict]:
    """BOARD_DEFAULTS merged with config.yaml `boards:` overrides."""
    merged = {k: dict(v) for k, v in BOARD_DEFAULTS.items()}
    for key, override in ((cfg or {}).get("boards") or {}).items():
        if key in merged and isinstance(override, dict):
            merged[key].update(override)
    return merged


def build_search_plan(cfg: dict | None = None, *, cities: bool = False,
                      location: str = "India") -> SearchPlan:
    """One search per title on every available board (+ per-city variants for
    LinkedIn/Indeed when `cities` is set, matching search-links.md)."""
    cfg = cfg or {}
    boards = boards_from_config(cfg)
    exp = tuple(cfg.get("experience_filter") or (4, 8))
    plan = SearchPlan()

    for key, meta in boards.items():
        if not meta.get("signed_in") and not meta.get("try_once"):
            plan.skipped.append(
                f"{meta['label']} (Space {meta['space']}): not signed in — "
                "sign in inside ego(lite) and set boards.<key>.signed_in: true")
            continue
        action = "try_once" if meta.get("try_once") and not meta.get("signed_in") else "search"
        # Instahyre leads with the candidate's matched feed, not a keyword search.
        if key == "instahyre":
            plan.steps.append(SearchStep(
                meta["space"], key, meta["label"], "matched", "(matched opportunities)",
                location, search_url(key, ""), "matched",
                "Review matched/recommended opportunities first; skip already-applied."))
        for family, titles in TITLE_FAMILIES.items():
            for title in titles:
                plan.steps.append(SearchStep(
                    meta["space"], key, meta["label"], family, title, location,
                    search_url(key, title, location, exp), action, meta.get("note", "")))
                if cities and key in ("linkedin", "indeed"):
                    for city in TARGET_CITIES:
                        plan.steps.append(SearchStep(
                            meta["space"], key, meta["label"], family, title, city,
                            search_url(key, title, city, exp), action, meta.get("note", "")))
    return plan


# --------------------------------------------------------------- targets ----

@dataclass
class Target:
    company: str
    careers_url: str
    priority: int          # 1 BFSI … 4 IT services (run-plan sections)
    section: str = ""


_ROW = re.compile(r"^\|\s*(?P<company>[^|]+?)\s*\|\s*(?P<url>https?://\S+?)\s*\|?\s*$")
_HEADING = re.compile(r"^##\s+Priority\s+(?P<n>\d+)\s*[:\-]\s*(?P<label>.+)$")


def parse_targets(text: str) -> list[Target]:
    """Parse targets.md tables into Target rows, in file (priority) order."""
    targets: list[Target] = []
    priority, section = 0, ""
    for line in text.splitlines():
        h = _HEADING.match(line.strip())
        if h:
            priority, section = int(h["n"]), h["label"].strip()
            continue
        m = _ROW.match(line.strip())
        if m and priority:
            company = m["company"].strip()
            if company.lower() in ("company", "---"):
                continue
            targets.append(Target(company, m["url"].strip(), priority, section))
    return targets


def targets_for_section(targets: list[Target], section: int | None) -> list[Target]:
    """Run-plan slicing: section 1 = Priority 1 companies, etc. None = all."""
    if section is None:
        return list(targets)
    return [t for t in targets if t.priority == section]


def plan_to_markdown(plan: SearchPlan, targets: list[Target] | None = None) -> str:
    lines = [
        "# Search links (generated by `python -m jobhunt boards`)",
        "",
        "One ego(lite) Space per source. Per-source minimum from "
        "preferences.md: at least one search per title family on every "
        "available board before spending extra time on any one source. "
        "Company career pages get at most ~25% of the listing budget.",
        "",
    ]
    for label, steps in plan.by_source().items():
        first = steps[0]
        lines += [f"## Space {first.space} — {label}", "",
                  "| Family | Title | Location | Search |", "|---|---|---|---|"]
        for s in steps:
            tag = "" if s.action == "search" else f" ({s.action})"
            lines.append(
                f"| {s.title_family} | {s.title}{tag} | {s.location} "
                f"| [open]({s.url}) |")
        lines.append("")
    if plan.skipped:
        lines += ["## Skipped (not signed in)", "",
                  *[f"- {s}" for s in plan.skipped], ""]
    if targets:
        lines += ["## Company career pages (targets.md, priority order)", "",
                  "| # | Company | Priority | Careers page |", "|---|---|---|---|"]
        for i, t in enumerate(targets, 1):
            lines.append(f"| {i} | {t.company} | {t.priority} | [careers]({t.careers_url}) |")
        lines.append("")
    return "\n".join(lines)
