#!/usr/bin/env pwsh
<#
.SYNOPSIS
    One pipeline: browser CSV + ATS + deterministic match + email.
#>
param(
    [switch]$NoSend,
    [switch]$Mock,
    [int]$Limit = 0,
    [string]$Scorer = 'keyword',
    [string]$BrowserCsv,
    [switch]$NoAts
)

$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $MyInvocation.MyCommand.Path)

$PY = if (Test-Path ".venv\Scripts\python.exe") {
    ".venv\Scripts\python.exe"
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    "python"
} else {
    throw "no python found"
}

$ARGS = @("-m", "jobhunt", "run", "--browser-latest", "--scorer", $Scorer)
if ($Mock) {
    $ARGS = @("-m", "jobhunt", "run", "--browser-latest", "--mock", "--scorer", "keyword")
} elseif (-not $NoSend) {
    $ARGS += "--send"
}
if ($Limit -gt 0) { $ARGS += @("--limit", $Limit) }
if ($BrowserCsv) { $ARGS += @("--browser-csv", $BrowserCsv) }
if ($NoAts) { $ARGS += "--no-ats" }

& $PY @ARGS