"""Project root discovery, .env loading and config.yaml access.

Everything is built with pathlib so the tool behaves the same on Windows and Unix.
Set JOBAGENT_ROOT to run against another project directory (the tests use this).
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Mapping

import yaml

PACKAGE_DIR = Path(__file__).resolve().parent


class ConfigError(RuntimeError):
    """Missing or malformed configuration. The message is user-facing."""


def default_root() -> Path:
    override = os.environ.get("JOBAGENT_ROOT")
    if override:
        return Path(override).expanduser().resolve()
    return PACKAGE_DIR.parent


def parse_dotenv(path: Path) -> dict[str, str]:
    """Minimal .env parser (KEY=VALUE, comments, quotes, optional 'export')."""
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        key, _, value = line.partition("=")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        elif " #" in value:
            value = value.split(" #", 1)[0].rstrip()
        values[key.strip()] = value
    return values


def load_yaml(path: Path) -> Any:
    if not path.is_file():
        raise ConfigError(f"Missing file: {path}")
    with path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def load_json(path: Path, default: Any = None) -> Any:
    if not path.is_file():
        return default
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


@dataclass
class Settings:
    root: Path
    config: dict[str, Any]
    env: dict[str, str]

    def resolve(self, rel: "str | os.PathLike[str]") -> Path:
        p = Path(rel)
        return p if p.is_absolute() else (self.root / p)

    def get(self, dotted: str, default: Any = None) -> Any:
        node: Any = self.config
        for part in dotted.split("."):
            if not isinstance(node, Mapping) or part not in node:
                return default
            node = node[part]
        return node

    def section(self, name: str) -> dict[str, Any]:
        value = self.config.get(name) or {}
        return value if isinstance(value, dict) else {}

    # --- well-known locations -------------------------------------------
    @property
    def results_dir(self) -> Path:
        return self.resolve(self.get("results_dir", "results"))

    @property
    def drafts_dir(self) -> Path:
        return self.resolve(self.get("drafts_dir", "drafts"))

    @property
    def mock_out_dir(self) -> Path:
        return self.resolve(self.get("mock_out_dir", "out/mock"))

    @property
    def seen_path(self) -> Path:
        return self.resolve(self.get("seen_file", "seen.json"))

    @property
    def digest_path(self) -> Path:
        return self.resolve(self.get("digest_file", "out/digest.html"))

    @property
    def tracker_path(self) -> Path:
        return self.resolve(self.get("tracker_csv", "out/tracker.csv"))

    @property
    def profile_path(self) -> Path:
        return self.resolve(self.get("profile_file", "profile.json"))

    @property
    def companies_path(self) -> Path:
        return self.resolve(self.get("companies_file", "companies.yaml"))

    @property
    def preferences_path(self) -> Path:
        return self.resolve("preferences.md")

    @property
    def cv_path(self) -> Path:
        return self.resolve("cv.md")

    @property
    def search_links_path(self) -> Path:
        return self.resolve("search_links.md")


def load_settings(root: "str | Path | None" = None) -> Settings:
    root_path = Path(root).expanduser().resolve() if root else default_root()
    config = load_yaml(root_path / "config.yaml")
    if not isinstance(config, dict):
        raise ConfigError("config.yaml must be a YAML mapping at the top level")
    # Real environment variables win over .env values.
    env = {**parse_dotenv(root_path / ".env"), **dict(os.environ)}
    return Settings(root=root_path, config=config, env=env)


def today_utc() -> date:
    return datetime.now(timezone.utc).date()


def new_run_id(now: datetime | None = None) -> str:
    return (now or datetime.now()).strftime("%Y%m%d-%H%M%S")
