"""Deletes OLD fetch output: results/<run-id>/ and drafts/<run-id>/ folders older than N days.

Protected (never touched): seen.json, out/tracker.csv, out/digest.html, .env, config.yaml,
profile.json, cv.md, preferences.md, companies.yaml, search_links.md and anything outside
results/ and drafts/. Symlinks are never followed.
"""

from __future__ import annotations

import os
import re
import shutil
import stat
from datetime import datetime, timedelta
from pathlib import Path
from typing import Iterable, Optional

TS_RE = re.compile(r"(\d{8})-(\d{6})")


def run_timestamp(folder: Path) -> datetime:
    match = TS_RE.search(folder.name)
    if match:
        try:
            return datetime.strptime(match.group(1) + match.group(2), "%Y%m%d%H%M%S")
        except ValueError:
            pass
    return datetime.fromtimestamp(folder.stat().st_mtime)


def find_stale_runs(
    root: Path,
    days: Optional[int],
    now: Optional[datetime] = None,
    keep: Iterable[str] = (),
) -> list[Path]:
    now = now or datetime.now()
    cutoff = now - timedelta(days=days) if days is not None else None
    keep_names = set(keep)
    found: list[Path] = []
    for base in (root / "results", root / "drafts"):
        if not base.is_dir():
            continue
        for child in sorted(base.iterdir()):
            if child.is_symlink() or not child.is_dir() or child.name in keep_names:
                continue
            if cutoff is None or run_timestamp(child) < cutoff:
                found.append(child)
    return found


def dir_size(path: Path) -> int:
    total = 0
    for dirpath, _dirnames, filenames in os.walk(path):
        for name in filenames:
            try:
                total += (Path(dirpath) / name).stat().st_size
            except OSError:
                pass
    return total


def _clear_readonly(func, path, _exc_info) -> None:  # Windows read-only files
    os.chmod(path, stat.S_IWRITE)
    func(path)


def delete_runs(root: Path, paths: Iterable[Path]) -> int:
    allowed = [(root / "results").resolve(), (root / "drafts").resolve()]
    removed = 0
    for path in paths:
        target = path.resolve()
        if target.parent not in allowed:
            raise ValueError(f"Refusing to delete outside results/ or drafts/: {path}")
        shutil.rmtree(target, onerror=_clear_readonly)
        removed += 1
    return removed
