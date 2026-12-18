# ============================================================================
# MERGED: /jobhunt-research + /jobhunt --browser-latest + /jobhunt
# PowerShell version - Windows native
# ============================================================================
#
# Usage:
#   .\jobhunt-all.ps1          Full run with browser research + ATS + email
#   .\jobhunt-all.ps1 -NoSend  Full run, digest stays on disk (no email)
#   .\jobhunt-all.ps1 -Mock    Offline test: no network, keyword scorer
#   .\jobhunt-all.ps1 -Limit 10   Cap LLM jobs (for tuning)
#   .\jobhunt-fast.ps1         ATS + keyword only (~60 seconds)
#
param(
    [switch]$NoSend,
    [switch]$Mock,
    [switch]$Quick,
    [int]$Limit = 0
)

$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $MyInvocation.MyCommand.Path)

# --- pick a python interpreter (cross-platform) -------------------------------
$PY = $null
if (Test-Path ".venv\Scripts\python.exe") {
    $PY = ".venv\Scripts\python.exe"
} elseif (Test-Path ".venv\bin\python") {
    $PY = ".venv\bin\python"
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    $PY = "python"
} elseif (Get-Command python3 -ErrorAction SilentlyContinue) {
    $PY = "python3"
} else {
    Write-Error "no python found"
    exit 1
}

# --- build args for python -m jobhunt run -----------------------------------
$ARGS = @("-m", "jobhunt", "run")

if (-not $NoSend -and -not $Mock) {
    $ARGS += "--send"
}

if ($Mock) {
    $ARGS += "--mock", "--scorer", "keyword"
} else {
    $ARGS += "--scorer", "llm"
}

if ($Limit -gt 0) {
    $ARGS += "--limit", $Limit
}

if (-not $Quick) {
    $ARGS += "--browser-latest"
}

# --- run the pipeline -------------------------------------------------------
Write-Host "=============================================================================="
Write-Host "RUNNING: jobhunt-research + ATS fetch + LLM screening + drafting + email"
Write-Host "=============================================================================="
Write-Host ""

Write-Host "[Phase 1/4] Running ego-browser research (LinkedIn, Naukri, boards)..."
Write-Host "  Browser research must be done via /jobhunt-research skill first"
Write-Host ""

Write-Host "[Phase 2/4] Running Python job-hunt pipeline..."

& $PY @ARGS