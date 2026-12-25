"""Deterministic browser-board search via ego-browser. No LLM is used."""

from __future__ import annotations

import json
import shutil
import subprocess
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlencode, urlsplit

from jobagent.boards import generate_search_links
from jobagent.config import ConfigError, Settings, new_run_id


def _script_path() -> Path:
    return Path(__file__).resolve().parent.parent / "scripts" / "jobboard_search.mjs"


def _plan(settings: Settings, run_id: str, today: date) -> dict[str, Any]:
    _, spaces = generate_search_links(settings)
    boards = []
    for space in spaces:
        rows = [row for row in space.rows if row.minimum]
        boards.append(
            {
                "name": space.board,
                "label": space.label,
                "rows": [{"title": row.title, "url": _search_url(space.board, row.url)} for row in rows],
            }
        )
    return {"runId": run_id, "now": today.isoformat(), "boards": boards}


def _search_url(board: str, url: str) -> str:
    if board != "linkedin":
        return url
    query = parse_qs(urlsplit(url).query)
    params = {
        "keywords": query.get("keywords", [""])[0],
        "location": query.get("location", ["India"])[0],
        "f_TPR": query.get("f_TPR", ["r172800"])[0],
        "start": "0",
    }
    return f"https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search?{urlencode(params)}"


def _write_csv(path: Path, listings: list[dict[str, Any]]) -> None:
    import csv

    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=["Title", "Company", "Location", "URL", "Source", "Posted", "Notes"],
        )
        writer.writeheader()
        for item in listings:
            writer.writerow(
                {
                    "Title": item.get("title", ""),
                    "Company": item.get("company", ""),
                    "Location": item.get("location", ""),
                    "URL": item.get("url", ""),
                    "Source": item.get("source", ""),
                    "Posted": item.get("posted", ""),
                    "Notes": item.get("notes", ""),
                }
            )


def _write_log(path: Path, result: dict[str, Any]) -> None:
    lines = [f"# Browser search log - {result['runId']}", ""]
    for name, board in result["boards"].items():
        lines.append(f"## {name}")
        lines.append(f"- status: {board['status']}")
        lines.append(f"- searches run: {board['searches']}")
        lines.append(f"- listings recorded: {board['listings']}")
        if board["errors"]:
            lines.append("- errors:")
            lines.extend(f"  - {error}" for error in board["errors"])
        if board.get("debug"):
            lines.append("- page samples:")
            lines.extend(f"  - {sample}" for sample in board["debug"] if sample)
        lines.append("")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_board_search(settings: Settings, today: date) -> tuple[str, Path]:
    """Run deterministic browser search and return (run_id, CSV path)."""
    executable = shutil.which("ego-browser")
    if not executable:
        raise ConfigError("ego-browser is not installed or not on PATH")

    run_id = new_run_id()
    run_dir = settings.results_dir / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    plan_path = run_dir / "board-search-plan.json"
    output_path = run_dir / "board-search-output.json"
    plan_path.write_text(json.dumps(_plan(settings, run_id, today), ensure_ascii=False), encoding="utf-8")

    script = _script_path().as_uri()
    code = f"await import({json.dumps(script)}).then(m => m.run({json.dumps(str(plan_path))}, {json.dumps(str(output_path))}))"
    try:
        completed = subprocess.run(
            [executable, "nodejs", "-e", code],
            cwd=settings.root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=1800,
            check=False,
        )
        if completed.returncode != 0:
            detail = (completed.stderr or completed.stdout or "ego-browser failed").strip()
            raise ConfigError(f"Browser board search failed: {detail[:500]}")
        if not output_path.is_file():
            raise ConfigError("Browser board search did not produce output")
        result = json.loads(output_path.read_text(encoding="utf-8"))
    finally:
        plan_path.unlink(missing_ok=True)
        output_path.unlink(missing_ok=True)
    csv_path = run_dir / "AI-Job-Hunt.csv"
    _write_csv(csv_path, result["listings"])
    _write_log(run_dir / "research-log.md", result)
    return run_id, csv_path
