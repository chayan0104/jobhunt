# Runs the complete local job-search pipeline: ATS boards + optional browser
# sweep (LinkedIn/Naukri/Foundit/Shine/Instahyre via /jobhunt-research).
#   .\jobhunt.ps1                        ATS only
#   .\jobhunt.ps1 -BrowserLatest         ATS + newest results/*/AI-Job-Hunt.csv
#   .\jobhunt.ps1 -BrowserCsv results\<id>\AI-Job-Hunt.csv
#   .\jobhunt.ps1 -NoAts -BrowserLatest  browser boards only
param(
  [switch]$Mock,
  [switch]$NoSend,
  [switch]$BrowserLatest,
  [switch]$NoAts,
  [string]$BrowserCsv,
  [int]$Limit = 120
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
  & .\setup.ps1
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

$arguments = @("-m", "jobhunt", "run")
if ($Mock) {
  $arguments += @("--mock", "--scorer", "keyword")
} elseif (-not $NoSend) {
  $arguments += "--send"
}
if ($Limit -gt 0) {
  $arguments += @("--limit", "$Limit")
}
if ($BrowserLatest) { $arguments += "--browser-latest" }
if ($BrowserCsv)    { $arguments += @("--browser-csv", "$BrowserCsv") }
if ($NoAts)         { $arguments += "--no-ats" }

& $python @arguments
exit $LASTEXITCODE
