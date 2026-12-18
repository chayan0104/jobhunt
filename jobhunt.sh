#!/usr/bin/env bash
# Cross-platform /jobhunt entry point — works in Git Bash, bash-in-Claude-Code,
# bash/zsh on Linux/macOS, and (via powershell.exe -Command) PowerShell.
#
#   ./jobhunt               # Real run: ATS + keyword filter + email (fast)
#   ./jobhunt --send        # Explicit: run + email
#   ./jobhunt --no-send     # Run, digest stays on disk (no email)
#   ./jobhunt --mock        # Offline fixtures, keyword scorer, no network
#   ./jobhunt --limit 10    # Cap LLM jobs while tuning filters
#   ./jobhunt --scorer keyword   # Offline keyword scorer (dev dry run)
#   ./jobhunt --browser-latest   # Include browser research CSV (from /jobhunt-research)
#
# No manual steps, no admin access, sends mail automatically (SMTP from .env).
#
# For FULL end-to-end including browser research, use:
#   ./jobhunt-all    # Includes ego-browser research + ATS + email
#   ./jobhunt-fast   # ATS + keyword only (~60 seconds, no LLM, no email)
set -euo pipefail

cd "$(dirname "$0")"

# --- pick a python interpreter: project venv first, then PATH ----------------
PY=""
if [[ -x .venv/Scripts/python.exe ]]; then
  PY=".venv/Scripts/python.exe"
elif [[ -x .venv/bin/python ]]; then
  PY=".venv/bin/python"
elif command -v python >/dev/null 2>&1; then
  PY="python"
elif command -v python3 >/dev/null 2>&1; then
  PY="python3"
else
  echo "error: no python found (expected .venv/Scripts/python.exe or .venv/bin/python)" >&2
  exit 1
fi

SEND=1
MOCK=0
SCORER="llm"
LIMIT=""
BROWSER_LATEST=0
BROWSER_CSV=""
NO_ATS=0
ARGS=("-m" "jobhunt" "run")

while [[ $# -gt 0 ]]; do
  case "$1" in
    --no-send)        SEND=0; shift ;;
    --send)           SEND=1; shift ;;
    --mock)           MOCK=1; shift ;;
    --scorer)         SCORER="$2"; shift 2 ;;
    --limit)          LIMIT="$2"; shift 2 ;;
    --browser-latest) BROWSER_LATEST=1; shift ;;
    --browser-csv)    BROWSER_CSV="$2"; shift 2 ;;
    --no-ats)         NO_ATS=1; shift ;;
    --*)              echo "unknown option: $1" >&2; exit 2 ;;
    *)                echo "unexpected argument: $1" >&2; exit 2 ;;
  esac
done

if [[ $SEND -eq 1 && $MOCK -eq 0 ]]; then
  ARGS+=("--send")
fi
if [[ $MOCK -eq 1 ]]; then
  ARGS+=("--mock" "--scorer" "keyword")
else
  ARGS+=("--scorer" "$SCORER")
fi
if [[ -n "$LIMIT" ]]; then
  ARGS+=("--limit" "$LIMIT")
fi
if [[ $BROWSER_LATEST -eq 1 ]]; then
  ARGS+=("--browser-latest")
fi
if [[ -n "$BROWSER_CSV" ]]; then
  ARGS+=("--browser-csv" "$BROWSER_CSV")
fi
if [[ $NO_ATS -eq 1 ]]; then
  ARGS+=("--no-ats")
fi

exec "$PY" "${ARGS[@]}"
