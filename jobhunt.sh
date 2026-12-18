#!/usr/bin/env bash
# Unified cross-platform job-hunt entry point — works in Git Bash, bash-in-Claude-Code,
# bash/zsh on Linux/macOS, and (via powershell.exe -Command) PowerShell.
#
# MODES (pick one):
#   ./jobhunt                    # DAILY: ATS fetch + LLM screen + email (default, ~2-5 min)
#   ./jobhunt --fast             # QUICK: ATS + keyword only, no LLM (~60 sec, no email unless --send)
#   ./jobhunt --all              # DEEP: Browser research + ATS + LLM + email (~90-120 min)
#                                 Requires /jobhunt-research skill run first to generate CSV
#
# OPTIONS (apply to any mode):
#   --no-send           Run, keep digest on disk (no email)
#   --send              Explicitly enable email (default for daily/deep, off for fast)
#   --mock              Offline fixtures, keyword scorer, no network
#   --limit N           Cap LLM jobs (cost guard)
#   --scorer keyword    Force keyword scorer (dev dry run)
#   --browser-csv PATH  Merge specific ego(lite) research CSV
#   --no-ats            Browser boards only (skip Greenhouse/Lever/Ashby)
#
# No manual steps, no admin access, sends mail automatically (SMTP from .env).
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

# --- mode selection ----------------------------------------------------------
MODE="daily"     # daily | fast | all
SEND=1
MOCK=0
SCORER="llm"
LIMIT=""
BROWSER_LATEST=0
BROWSER_CSV=""
NO_ATS=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --fast)           MODE="fast"; shift ;;
    --all)            MODE="all"; shift ;;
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

# --- mode-specific defaults --------------------------------------------------
case "$MODE" in
  fast)
    # Fast mode: keyword scorer, no draft, no email unless --send explicit
    SCORER="keyword"
    NO_DRAFT=1
    [[ $SEND -eq 1 ]] || SEND=0  # default no-send for fast
    ;;
  all)
    # Deep mode: include browser research CSV, full LLM pipeline
    BROWSER_LATEST=1
    NO_DRAFT=0
    ;;
  daily|*)
    # Daily mode: LLM scorer, draft enabled, email by default
    NO_DRAFT=0
    ;;
esac

# --- build args for python -m jobhunt run -----------------------------------
ARGS=("-m" "jobhunt" "run")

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

if [[ ${NO_DRAFT:-0} -eq 1 ]]; then
  ARGS+=("--no-draft")
fi

# --- run the pipeline --------------------------------------------------------
case "$MODE" in
  fast)
    echo "=============================================================================="
    echo "FAST MODE: ATS fetch + keyword filter (no LLM, no browser research)"
    echo "=============================================================================="
    ;;
  all)
    echo "=============================================================================="
    echo "DEEP MODE: Browser research (from /jobhunt-research) + ATS + LLM + email"
    echo "=============================================================================="
    echo ""
    echo "[1/4] Merging latest ego(lite) research CSV (results/*/AI-Job-Hunt.csv)..."
    echo "[2/4] Fetching ATS boards (Greenhouse, Lever, Ashby, SmartRecruiters)..."
    echo "[3/4] LLM screening (batched) + drafting for top matches..."
    echo "[4/4] Building digest + sending email..."
    echo ""
    ;;
  daily|*)
    echo "=============================================================================="
    echo "DAILY MODE: ATS fetch + LLM screening + drafting + email"
    echo "=============================================================================="
    echo ""
    echo "[1/3] Fetching ATS boards (Greenhouse, Lever, Ashby, SmartRecruiters)..."
    echo "[2/3] LLM screening (batched) + drafting for top matches..."
    echo "[3/3] Building digest + sending email..."
    echo ""
    ;;
esac

exec "$PY" "${ARGS[@]}"