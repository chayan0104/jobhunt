"""Shared fixtures. Tests never touch the real seen.json, results/ or drafts/ folders."""

from __future__ import annotations

import shutil
import sys
from datetime import date
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from jobagent.config import load_yaml  # noqa: E402

TODAY = date(2026, 1, 10)


@pytest.fixture
def today() -> date:
    return TODAY


@pytest.fixture
def filters() -> dict:
    return load_yaml(REPO / "config.yaml")["filters"]


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A throwaway copy of the config files, with JOBAGENT_ROOT pointing at it."""
    for name in ["config.yaml", "companies.yaml", "profile.json", "preferences.md", "cv.md"]:
        shutil.copy(REPO / name, tmp_path / name)
    monkeypatch.setenv("JOBAGENT_ROOT", str(tmp_path))
    return tmp_path
