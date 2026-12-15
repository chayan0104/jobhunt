# Fully automatic daily run: fetch ATS boards -> filter -> LLM screen/draft
# -> digest email (with CSV/summary/drafts attached).
#
#   .\run.ps1                  real run + email
#   .\run.ps1 -NoSend          real run, no email (digest stays on disk)
#   .\run.ps1 -Mock            offline fixtures, keyword scorer, no email
#   .\run.ps1 -Limit 10        cap LLM jobs while tuning filters
#
# Scheduling: register this script daily with Windows Task Scheduler
# (see "Make it run itself" in docs/getting-started.md). Use ONE scheduler
# only — a second one would keep a separate seen.json store and email
# overlapping jobs.
param(
  [switch]$NoSend,
  [switch]$Mock,
  [int]$Limit = 0
)

$ErrorActionPreference = "Continue"
$Root = $PSScriptRoot
Set-Location $Root
New-Item -ItemType Directory -Force -Path (Join-Path $Root "logs") | Out-Null
$stamp = Get-Date -Format "yyyy-MM-dd-HHmm"
$log = Join-Path $Root "logs\run-$stamp.log"

# Keep Windows awake for the (few) minutes this takes.
try {
  Add-Type -Namespace Win -Name Power2 -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint f);' -ErrorAction SilentlyContinue
  [Win.Power2]::SetThreadExecutionState([uint32]2147483651) | Out-Null
} catch {}

# Python: prefer the project venv, fall back to PATH.
$py = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { $py = "python" }

# Legacy credential bridge: if .env has no SMTP_PASS but the old
# setup-email.ps1 saved .secrets\gmail.xml, decrypt it for this process only.
$envFile = Join-Path $Root ".env"
$envText = if (Test-Path $envFile) { Get-Content $envFile -Raw } else { "" }
if ($envText -notmatch '(?m)^SMTP_PASS=\S+' -and (Test-Path (Join-Path $Root ".secrets\gmail.xml"))) {
  try {
    $secure = Import-Clixml (Join-Path $Root ".secrets\gmail.xml")
    $env:SMTP_PASS = [Runtime.InteropServices.Marshal]::PtrToStringAuto(
      [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure))
    if (-not $env:SMTP_USER) { $env:SMTP_USER = "chayansamanta8@gmail.com" }
    if (-not $env:MAIL_TO)  { $env:MAIL_TO  = "chayansamanta8@gmail.com" }
    "loaded SMTP_PASS from .secrets\gmail.xml" | Add-Content $log
  } catch { "could not read .secrets\gmail.xml: $_" | Add-Content $log }
}

$argsList = @("-m", "jobhunt", "run")
if ($Mock) { $argsList += @("--mock", "--scorer", "keyword") }
elseif (-not $NoSend) { $argsList += "--send" }
if ($Limit -gt 0) { $argsList += @("--limit", "$Limit") }

"=== run started $(Get-Date) : python $($argsList -join ' ') ===" | Add-Content $log
& $py @argsList 2>&1 | Tee-Object -FilePath $log -Append
$code = $LASTEXITCODE
"=== run finished $(Get-Date) exit=$code ===" | Add-Content $log

try { [Win.Power2]::SetThreadExecutionState([uint32]2147483648) | Out-Null } catch {}

if ($code -ne 0 -and -not $Mock) {
  # Never fail silently overnight: email the FAILED notice with this log.
  & $py -m jobhunt failure --note "The automatic job-hunt run exited with code $code. Common causes: missing/expired API key in .env, wrong model id, no network, or SMTP App Password revoked. Last log lines are attached." --log $log 2>&1 | Add-Content $log
}
exit $code
