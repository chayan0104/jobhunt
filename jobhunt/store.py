"""seen.json doubles as the dedupe index AND the application tracker."""
from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

from .dedupe import _norm, canonical_url
from .fetch import Job

_LEGAL_SUFFIXES = {"pvt", "ltd", "private", "limited", "inc", "llc", "corp",
                   "corporation", "company", "co"}
_LEVEL_TOKENS = {"senior", "sr", "junior", "jr", "staff", "principal",
                 "lead", "ii", "iii", "iv", "1", "2", "3", "4",
                 "l1", "l2", "l3", "level"}
_PLACEHOLDER_REQ = {"", "not stated", "unverified", "none", "-"}


def _company_key(text: str) -> str:
    toks = [t for t in _norm(text).split() if t not in _LEGAL_SUFFIXES]
    return " ".join(toks)


def _title_key(text: str) -> str:
    """Title ignoring seniority/level wording: the same requisition is often
    reposted as 'DevOps Engineer II', 'Senior DevOps Engineer', 'Sr. ...'."""
    return " ".join(t for t in _norm(text).split() if t not in _LEVEL_TOKENS)


def _location_compatible(a: str, b: str) -> bool:
    na, nb = _norm(a), _norm(b)
    if not na or not nb or na == nb:
        return True
    ta, tb = set(na.split()), set(nb.split())
    if ta & tb - {"remote"}:
        return True  # share a place token (a city, or india)
    # Both remote with no place token in common: compatible only when neither
    # names a different hiring country (no country token on at least one side).
    countries = {"india", "us", "usa", "uk", "global", "worldwide"}
    return bool(ta & {"remote"}) and bool(tb & {"remote"}) \
        and not (ta & countries - tb) and not (tb & countries - ta)


def _urls_of(d: dict) -> set[str]:
    raw = [d.get("url"), d.get("official_url"), *(d.get("source_urls") or [])]
    return {u for u in (canonical_url(x) for x in raw if x) if u}


def _same_role(a: dict, b: dict) -> bool:
    """Cross-source identity for applied matching: same canonical URL (any of
    url/official/source URLs), or same company + real requisition id, or same
    company + level-stripped title + compatible location."""
    if _urls_of(a) & _urls_of(b):
        return True
    if _company_key(a.get("company", "")) != _company_key(b.get("company", "")):
        return False
    req_a = _norm(a.get("requisition_id", ""))
    req_b = _norm(b.get("requisition_id", ""))
    if req_a and req_b and req_a not in _PLACEHOLDER_REQ \
            and req_b not in _PLACEHOLDER_REQ and req_a == req_b:
        return True
    return (_title_key(a.get("title", "")) == _title_key(b.get("title", ""))
            and bool(_title_key(a.get("title", "")))
            and _location_compatible(a.get("location", ""), b.get("location", "")))


def _job_as_dict(job: Job) -> dict:
    return {
        "company": job.company, "title": job.title, "location": job.location,
        "url": job.url, "official_url": job.official_url,
        "source_urls": job.source_urls, "requisition_id": job.requisition_id,
    }


class Store:
    def __init__(self, path: str | Path = "seen.json"):
        self.path = Path(path)
        self.data: dict[str, dict] = {}
        if self.path.exists():
            try:
                self.data = json.loads(self.path.read_text())
            except json.JSONDecodeError:
                print(f"  ! {self.path} corrupt, starting fresh")

    def is_applied(self, job_id: str) -> bool:
        return bool(self.data.get(job_id, {}).get("applied"))

    def is_applied_job(self, job: Job) -> bool:
        """True when this posting is a job the candidate already applied to —
        matched across sources, not just by exact job_id: the same opening
        found on a board (`browser:linkedin:...`) must not resurface after
        applying via its ATS listing (`greenhouse:...`), or vice versa.
        Only rows explicitly marked applied match; merely-seen rows never
        suppress a job."""
        if self.is_applied(job.job_id):
            return True
        mine = _job_as_dict(job)
        return any(row.get("applied") and _same_role(mine, row)
                   for row in self.data.values())

    def unseen(self, jobs: list[Job]) -> list[Job]:
        return [j for j in jobs if j.job_id not in self.data]

    def record(self, jobs: list[Job], emailed: bool) -> None:
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        for j in jobs:
            self.data.setdefault(j.job_id, {
                "first_seen": now,
                "company": j.company,
                "title": j.title,
                "location": j.location,
                "url": j.url,
                "official_url": j.official_url or "",
                "source_urls": list(j.source_urls or []),
                "requisition_id": j.requisition_id or "",
                "score": j.score,
                "reason": j.reason,
                "emailed": emailed,
                "applied": False,
                "applied_on": None,
            })
        self.save()

    def followups(self, min_days: int = 7, now: datetime | None = None) -> list[dict]:
        """Applied jobs gone quiet for at least `min_days` — your nudge list.

        Landing a job is mostly follow-through: after you mark a job applied
        (`python -m jobhunt applied <id>`), this surfaces it once a week of
        silence has passed so you can send a polite follow-up instead of the
        application dying quietly. Oldest application first.
        """
        now = now or datetime.now(timezone.utc)
        due = []
        for job_id, row in self.data.items():
            if not row.get("applied") or not row.get("applied_on"):
                continue
            try:
                when = datetime.fromisoformat(str(row["applied_on"]).replace("Z", "+00:00"))
            except ValueError:
                continue
            if when.tzinfo is None:
                when = when.replace(tzinfo=timezone.utc)
            days = (now - when).days
            if days >= int(min_days):
                due.append({**row, "job_id": job_id, "days_since": days})
        return sorted(due, key=lambda r: -r["days_since"])

    def mark_applied(self, job_id: str) -> bool:
        if job_id not in self.data:
            return False
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        target = self.data[job_id]
        # Flag every tracked copy of the same opening (ATS + board rows), so
        # the tracker never shows an unapplied duplicate of an applied job.
        for row in self.data.values():
            if _same_role(target, row):
                row["applied"] = True
                row.setdefault("applied_on", None)
                if not row.get("applied_on"):
                    row["applied_on"] = now
        self.save()
        return True

    def stats(self) -> dict:
        return {
            "tracked": len(self.data),
            "emailed": sum(1 for v in self.data.values() if v.get("emailed")),
            "applied": sum(1 for v in self.data.values() if v.get("applied")),
        }

    def export_csv(self, path: str | Path = "out/tracker.csv") -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        cols = ["first_seen", "company", "title", "location", "score",
                "reason", "applied", "applied_on", "url"]
        with path.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=["job_id"] + cols, extrasaction="ignore")
            w.writeheader()
            for jid, row in sorted(self.data.items(),
                                   key=lambda kv: kv[1].get("first_seen", ""), reverse=True):
                w.writerow({"job_id": jid, **row})
        return path

    def save(self) -> None:
        self.path.write_text(json.dumps(self.data, indent=2, ensure_ascii=False))
