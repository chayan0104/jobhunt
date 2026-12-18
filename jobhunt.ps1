#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Unified cross-platform job-hunt entry point for PowerShell.

.DESCRIPTION
    MODES (pick one):
      .\jobhunt.ps1              # DAILY: ATS fetch + LLM screen + email (default, ~2-5 min)
      .\jobhunt.ps1 -Fast        # QUICK: ATS + keyword only, no LLM (~60 sec, no email unless -Send)
      .\jobhunt.ps1 -All         # DEEP: Browser research + ATS + LLM + email (~90-120 min)
                                 Requires /jobhunt-research skill run first to generate CSV

    OPTIONS (apply to any mode):
      -NoSend           Run, keep digest on disk (no email)
      -Send             Explicitly enable email (default for daily/deep, off for fast)
      -Mock             Offline fixtures, keyword scorer, no network
      -Limit N          Cap LLM jobs (cost guard)
      -Scorer keyword   Force keyword scorer (dev dry run)
      -BrowserCsv PATH  Merge specific ego(lite) research CSV
      -NoAts            Browser boards only (skip Greenhouse/Lever/Ashby)

    No manual steps, no admin access, sends mail automatically (SMTP from .env).
#>

param(
    [ValidateSet('daily','fast','all')]
    [string]$Mode = 'daily',

    [switch]$NoSend,
    [switch]$Send,
    [switch]$Mock,
    [string]$Scorer = 'llm',
    [int]$Limit = 0,
    [switch]$BrowserLatest,
    [string]$BrowserCsv,
    [switch]$NoAts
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

# --- mode-specific defaults --------------------------------------------------
$NoDraft = $false
$ActualSend = $true

switch ($Mode) {
    'fast' {
        $Scorer = 'keyword'
        $NoDraft = $true
        $ActualSend = $false  # default no-send for fast
        if ($Send) { $ActualSend = $true }
        Write-Host "=============================================================================="
        Write-Host "FAST MODE: ATS fetch + keyword filter (no LLM, no browser research)"
        Write-Host "=============================================================================="
    }
    'all' {
        $BrowserLatest = $true
        $NoDraft = $false
        Write-Host "=============================================================================="
        Write-Host "DEEP MODE: Browser research (from /jobhunt-research) + ATS + LLM + email"
        Write-Host "=============================================================================="
        Write-Host ""
        Write-Host "[1/4] Merging latest ego(lite) research CSV (results/*/AI-Job-Hunt.csv)..."
        Write-Host "[2/4] Fetching ATS boards (Greenhouse, Lever, Ashby, SmartRecruiters)..."
        Write-Host "[3/4] LLM screening (batched) + drafting for top matches..."
        Write-Host "[4/4] Building digest + sending email..."
        Write-Host ""
    }
    default {  # daily
        $NoDraft = $false
        if ($NoSend) { $ActualSend = $false }
        Write-Host "=============================================================================="
        Write-Host "DAILY MODE: ATS fetch + LLM screening + drafting + email"
        Write-Host "=============================================================================="
        Write-Host ""
        Write-Host "[1/3] Fetching ATS boards (Greenhouse, Lever, Ashby, SmartRecruiters)..."
        Write-Host "[2/3] LLM screening (batched) + drafting for top matches..."
        Write-Host "[3/3] Building digest + sending email..."
        Write-Host ""
    }
}

# --- build args for python -m jobhunt run -----------------------------------
$ARGS = @("-m", "jobhunt", "run")

if ($ActualSend -and -not $Mock) {
    $ARGS += "--send"
}

if ($Mock) {
    $ARGS += "--mock", "--scorer", "keyword"
} else {
    $ARGS += "--scorer", $Scorer
}

if ($Limit -gt 0) {
    $ARGS += "--limit", $Limit
}

if ($BrowserLatest) {
    $ARGS += "--browser-latest"
}

if ($BrowserCsv) {
    $ARGS += "--browser-csv", $BrowserCsv
}

if ($NoAts) {
    $ARGS += "--no-ats"
}

if ($NoDraft) {
    $ARGS += "--no-draft"
}

# --- run the pipeline --------------------------------------------------------
& $PY @ARGS