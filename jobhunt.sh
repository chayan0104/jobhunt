#!/usr/bin/env bash
# jobhunt.sh — Cross-platform entry point for the job-hunt pipeline.
# Runs `python -m jobhunt run ...` auto-detecting the venv Python on Windows/Linux/macOS.
#
# Usage:
#   ./jobhunt                 — run pipeline, send email
#   ./jobhunt --no-send       — run pipeline, skip email
#   ./jobhunt --mock          — offline dry run with bundled fixtures
#   ./jobhunt --limit N       — cap at N matched jobs
#   ./jobhunt --scorer llm    — use LLM instead of deterministic matcher
set -euo pipefail

# Resolve the project root (works when script is run from anywhere)
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="SCRIPT_DIR"

# Auto-detect venv Python across Windows, Linux, macOS
if [ -f "$PROJECT_ROOT/.venv/Scripts/python.exe" ]; then
    PYTHON="$PROJECT_ROOT/.venv/Scripts/python.exe"
elif [ -f "$PROJECT_ROOT/.venv/bin/python" ]; then
    PYTHON="$PROJECT_ROOT/.venv/bin/python"
else
    PYTHON="python3"
fi

# Delegate to the Python module
exec "$PYTHON" -m jobhunt run "$@"