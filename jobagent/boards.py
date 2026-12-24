"""ego(lite) search plan for signed-in boards -> search_links.md.

Title families and locations are read from preferences.md (Target roles) plus profile.json
(target_titles). Board order and per-board settings come from config.yaml.
One ego(lite) Space per source. Within each board, the first search of every family is marked
as the per-source minimum and must be done before extra time is spent on any one board.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional
from urllib.parse import quote, quote_plus

from pathlib import Path

from jobagent.config import Settings, load_json

BOARD_LABELS = {
    "linkedin": "LinkedIn",
    "naukri": "Naukri",
    "foundit": "Foundit",
    "shine": "Shine",
    "instahyre": "Instahyre",
    "indeed": "Indeed",
    "cutshort": "Cutshort",
    "wellfound": "Wellfound",
    "hirist": "Hirist",
    "glassdoor": "Glassdoor India",
}
BOARD_NOTES = {
    "linkedin": "Signed in. Past 2 days (f_TPR). Remote and Hybrid preferred.",
    "naukri": "Signed in. Experience 4-8, freshest first.",
    "foundit": "Signed in. Experience 4-8, freshest first.",
    "shine": "Signed in. Experience 4-8, freshest first.",
    "instahyre": "Signed in. Check matched opportunities first, then search by title in-site.",
    "indeed": "Try ONCE. Skip the board if a Cloudflare or CAPTCHA check appears.",
    "cutshort": "Optional. Search only if signed in.",
    "wellfound": "Optional. Search only if signed in.",
    "hirist": "Optional. Search only if signed in.",
    "glassdoor": "Optional. Search only if signed in.",
}
DEFAULT_FAMILY_RULES = [
    ("devsecops", r"devsecops"),
    ("devops", r"devops|release|ci/cd|kubernetes|k8s|\beks\b"),
    ("sre-platform", r"\bsre\b|site reliability|platform"),
    ("cloud-infra", r"cloud|infrastructure|reliability"),
]


@dataclass
class SearchRow:
    family: str
    title: str
    location: str
    url: str
    minimum: bool = False
    note: str = ""


@dataclass
class Space:
    letter: str
    board: str
    label: str
    note: str
    rows: list[SearchRow] = field(default_factory=list)


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def parse_target_roles(prefs_text: str) -> list[str]:
    """Read the 'Target roles:' bullet from preferences.md."""
    match = re.search(r"Target roles?:\s*(.+)", prefs_text or "", re.I)
    if not match:
        return []
    raw = match.group(1).strip().rstrip(".")
    roles = [r.strip() for r in re.split(r",(?![^()]*\))", raw) if r.strip()]
    return roles


def family_for(role: str, rules: Optional[list[tuple[str, str]]] = None) -> str:
    for family, pattern in rules or DEFAULT_FAMILY_RULES:
        if re.search(pattern, role, re.I):
            return family
    return "other"


def collect_roles(prefs_text: str, profile: dict, rules: Optional[list[tuple[str, str]]] = None) -> list[tuple[str, str]]:
    """(family, role) pairs: preferences target roles first, then profile target_titles, de-duplicated."""
    candidates = parse_target_roles(prefs_text) + list(profile.get("target_titles") or [])
    seen: set[str] = set()
    out: list[tuple[str, str]] = []
    for role in candidates:
        if re.match(r"senior\s", role, re.I):  # the base title already covers "Senior X"
            continue
        key = role.lower()
        if key in seen:
            continue
        seen.add(key)
        family = family_for(role, rules)
        if family != "other":
            out.append((family, role))
    return out


def board_url(board: str, role: str, location: str, exp_min: int, exp_max: int) -> str:
    q = quote(role, safe="")
    qp = quote_plus(role)
    loc = quote(location, safe="")
    if board == "linkedin":
        return f"https://www.linkedin.com/jobs/search/?keywords={q}&location={loc}&f_TPR=r172800"
    if board == "naukri":
        return f"https://www.naukri.com/{slugify(role)}-jobs?experience={exp_min}"
    if board == "foundit":
        return f"https://www.foundit.in/srp/results?query={qp}&experienceRanges={exp_min}~{exp_max}"
    if board == "shine":
        return f"https://www.shine.com/job-search/{slugify(role)}-jobs"
    if board == "instahyre":
        return "https://www.instahyre.com/search-jobs/"
    if board == "indeed":
        return f"https://in.indeed.com/jobs?q={qp}&l={quote_plus(location)}&fromage=2"
    if board == "cutshort":
        return "https://cutshort.io/jobs"
    if board == "wellfound":
        return f"https://wellfound.com/jobs?query={qp}"
    if board == "hirist":
        return f"https://www.hirist.tech/search/{qp}"
    if board == "glassdoor":
        return f"https://www.glassdoor.co.in/Job/jobs.htm?sc.keyword={qp}"
    raise ValueError(f"unknown board '{board}'")


def build_search_plan(
    roles: list[tuple[str, str]],
    board_order: list[str],
    boards_cfg: dict,
    location: str,
    exp: tuple[int, int],
) -> list[Space]:
    spaces: list[Space] = []
    letters = iter("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
    for board in board_order:
        if board not in boards_cfg:
            continue
        signed_in = bool((boards_cfg.get(board) or {}).get("signed_in", True))
        note = BOARD_NOTES.get(board, "")
        if not signed_in:
            note = f"{note} Not marked signed in: search only if you are signed in."
        space = Space(letter=next(letters), board=board, label=BOARD_LABELS.get(board, board), note=note)
        if board == "instahyre":
            space.rows.append(SearchRow("matched", "(matched opportunities)", location, board_url(board, "", location, *exp), minimum=True, note="Check matched opportunities first"))
        seen_families: set[str] = set()
        for family, role in roles:
            space.rows.append(
                SearchRow(
                    family=family,
                    title=role,
                    location=location,
                    url=board_url(board, role, location, *exp),
                    minimum=family not in seen_families,
                    note="search by title in-site" if board in ("instahyre", "cutshort") else "",
                )
            )
            seen_families.add(family)
        spaces.append(space)
    return spaces


def render_search_links(spaces: list[Space], location: str, exp: tuple[int, int], generated: str) -> str:
    out = [
        "# Search links (generated by `python -m jobagent boards`)",
        "",
        f"Generated {generated}. Location: {location}. Experience: {exp[0]}-{exp[1]} years. Window: last 2 days.",
        "",
        "One ego(lite) Space per source. Per-source minimum: do every row marked `yes` on each board",
        "before spending extra time on any one source. Source priority follows config.yaml.",
        "",
    ]
    for sp in spaces:
        out += [
            f"## Space {sp.letter} - {sp.label}",
            "",
            f"_{sp.note}_",
            "",
            "| Family | Title | Location | Minimum | Search | Note |",
            "|---|---|---|---|---|---|",
        ]
        for row in sp.rows:
            minimum = "yes" if row.minimum else "no"
            out.append(f"| {row.family} | {row.title} | {row.location} | {minimum} | [open]({row.url}) | {row.note} |")
        out.append("")
    return "\n".join(out) + "\n"


def generate_search_links(settings: Settings) -> tuple[Path, list[Space]]:
    """Build the plan from preferences.md + profile.json + config.yaml and write search_links.md."""
    prefs_path = settings.preferences_path
    prefs_text = prefs_path.read_text(encoding="utf-8") if prefs_path.is_file() else ""
    profile = load_json(settings.profile_path, {}) or {}
    search = settings.section("search")
    rules_cfg = search.get("family_rules")
    rules = (
        [(str(r["family"]), str(r["pattern"])) for r in rules_cfg] if rules_cfg else DEFAULT_FAMILY_RULES
    )
    location = str(search.get("location", "India"))
    exp_list = settings.get("experience_filter", [4, 8]) or [4, 8]
    exp = (int(exp_list[0]), int(exp_list[1]))
    order = list(search.get("board_order") or list(BOARD_LABELS))
    roles = collect_roles(prefs_text, profile, rules)
    spaces = build_search_plan(roles, order, settings.section("boards"), location, exp)
    text = render_search_links(spaces, location, exp, datetime.now().strftime("%Y-%m-%d %H:%M"))
    settings.search_links_path.write_text(text, encoding="utf-8")
    return settings.search_links_path, spaces
