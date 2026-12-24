"""seen.json: the dedupe index, explicit application tracker and sent-email log.

- "seen" holds every ATS/browser listing fetched by the pipeline.
- "applied" holds ONLY jobs the user explicitly marks with `python -m jobagent applied <id>`.
- Store(None) is an in-memory store used by --mock runs: it never reads or writes seen.json.
"""

from __future__ import annotations

import csv
import json
import os
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Optional

from jobagent.config import ConfigError
from jobagent.dedupe import norm_text
from jobagent.fetch import Job, normalize_url

TRACKER_COLUMNS = ["job_id", "title", "company", "location", "url", "source", "applied_at", "note", "followed_up"]


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class Store:
    def __init__(self, path: Optional[Path]):
        self.path = path
        self.data: dict[str, Any] = {"version": 1, "seen": {}, "applied": {}, "emailed": {}}
        self._index_cache: Optional[tuple[set[str], set[str], set[tuple[str, str]]]] = None
        if path is not None and path.is_file():
            raw = path.read_text(encoding="utf-8").strip() or "{}"
            try:
                loaded = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise ConfigError(
                    f"{path} is not valid JSON ({exc}). Fix or move it aside before running."
                ) from exc
            self.data["seen"] = loaded.get("seen") or {}
            self.data["applied"] = loaded.get("applied") or {}
            self.data["emailed"] = loaded.get("emailed") or {}

    @property
    def seen(self) -> dict[str, Any]:
        return self.data["seen"]

    @property
    def applied(self) -> dict[str, Any]:
        return self.data["applied"]

    @property
    def emailed(self) -> dict[str, Any]:
        return self.data["emailed"]

    # --- dedupe ----------------------------------------------------------
    def is_new(self, job: Job, run_id: str) -> bool:
        """True if never seen, or seen only within this same run (so re-running a run works)."""
        entry = self.seen.get(job.job_id)
        return entry is None or entry.get("last_run") == run_id

    def record_seen(self, job: Job, run_id: str, decision: str) -> None:
        now = _now_iso()
        entry = dict(self.seen.get(job.job_id) or {})
        entry.setdefault("first_seen", now)
        entry.setdefault("first_run", run_id)
        entry.update(
            {
                "title": job.title,
                "company": job.company,
                "location": job.location,
                "url": job.url,
                "source": job.source,
                "posted": job.posted.isoformat() if job.posted else "",
                "last_seen": now,
                "last_run": run_id,
                "last_decision": decision,
            }
        )
        self.seen[job.job_id] = entry

    def prune_rejected(self) -> None:
        """Remove entries that are only prefilter rejects."""
        rejected_ids = [
            job_id
            for job_id, entry in self.seen.items()
            if entry.get("last_decision") == "rejected"
        ]
        for job_id in rejected_ids:
            del self.seen[job_id]

    # --- application tracker ---------------------------------------------
    def _index(self) -> tuple[set[str], set[str], set[tuple[str, str]]]:
        if self._index_cache is None:
            ids = set(self.applied)
            urls: set[str] = set()
            pairs: set[tuple[str, str]] = set()
            for rec in self.applied.values():
                if rec.get("url"):
                    urls.add(normalize_url(rec["url"]))
                pairs.add((norm_text(rec.get("company")), norm_text(rec.get("title"))))
            self._index_cache = (ids, urls, pairs)
        return self._index_cache

    def is_applied_job(self, job: Job) -> bool:
        """Matches by job id, normalised URL, or company + title (conservative: excludes repeats)."""
        ids, urls, pairs = self._index()
        if job.job_id in ids:
            return True
        if job.url_key and job.url_key in urls:
            return True
        return bool(job.company and job.title and (norm_text(job.company), norm_text(job.title)) in pairs)

    def mark_applied(self, job_id: str, note: str = "") -> dict[str, Any]:
        if job_id not in self.seen:
            raise KeyError(f"Unknown job id '{job_id}'. Run the pipeline first so the job exists in seen.json.")
        entry = self.seen[job_id]
        record = {
            "job_id": job_id,
            "title": entry.get("title", ""),
            "company": entry.get("company", ""),
            "location": entry.get("location", ""),
            "url": entry.get("url", ""),
            "source": entry.get("source", ""),
            "applied_at": _now_iso(),
            "note": note,
            "followed_up": False,
        }
        self.applied[job_id] = record
        entry["status"] = "applied"
        self._index_cache = None
        return record

    def is_emailed(self, run_id: str) -> bool:
        return run_id in self.emailed

    def record_emailed(self, run_id: str, recipient: str, digest_hash: str) -> None:
        self.emailed[run_id] = {
            "sent_at": _now_iso(),
            "recipient": recipient,
            "digest_hash": digest_hash,
        }

    def followups(self, days: int, today: Optional[date] = None) -> list[dict[str, Any]]:
        today = today or datetime.now(timezone.utc).date()
        due = []
        for rec in self.applied.values():
            if rec.get("followed_up"):
                continue
            try:
                applied_day = datetime.fromisoformat(rec["applied_at"]).date()
            except (KeyError, ValueError):
                continue
            if (today - applied_day).days >= days:
                due.append(rec)
        return sorted(due, key=lambda r: r.get("applied_at", ""))

    def stats(self) -> dict[str, Any]:
        by_source: dict[str, int] = {}
        for entry in self.seen.values():
            family = str(entry.get("source", "unknown")).split(":")[0]
            by_source[family] = by_source.get(family, 0) + 1
        last_run = max((e.get("last_run", "") for e in self.seen.values()), default="")
        return {
            "seen_jobs": len(self.seen),
            "applied": len(self.applied),
            "by_source": by_source,
            "last_run": last_run,
        }

    # --- persistence -----------------------------------------------------
    def save(self) -> None:
        if self.path is None:  # mock / in-memory: never touch disk
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(json.dumps(self.data, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.path)

    def export_tracker(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8-sig", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=TRACKER_COLUMNS, extrasaction="ignore")
            writer.writeheader()
            for rec in sorted(self.applied.values(), key=lambda r: r.get("applied_at", "")):
                writer.writerow(rec)
