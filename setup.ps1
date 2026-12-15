# ONE-TIME SETUP for the automatic pipeline.
#   .\setup.ps1
# Creates .venv, installs requirements, creates .env from .env.example, and
# prompts for the two secrets it needs. Re-running only re-prompts for secrets.
# Gmail first: create an App Password (needs 2-Step Verification on):
#   https://myaccount.google.com/apppasswords
$Root = $PSScriptRoot
Set-Location $Root

if (-not (Test-Path ".venv\Scripts\python.exe")) {
  python -m venv .venv
}
.\.venv\Scripts\python.exe -m pip install -q -r requirements.txt
if ($LASTEXITCODE -ne 0) { Write-Host "pip install failed"; exit 1 }

$envFile = Join-Path $Root ".env"
if (-not (Test-Path $envFile)) {
  Copy-Item ".env.example" ".env"
  Write-Host "Created .env from .env.example"
}

function Set-EnvValue([string]$Name, [string]$Value) {
  $lines = @(Get-Content $envFile)
  $found = $false
  for ($i = 0; $i -lt $lines.Count; $i++) {
    if ($lines[$i] -match "^$Name=") { $lines[$i] = "$Name=$Value"; $found = $true }
  }
  if (-not $found) { $lines += "$Name=$Value" }
  Set-Content $envFile ($lines -join "`r`n")
}

$email = Read-Host "Gmail address (sends from and to this)"
if ($email) { Set-EnvValue "SMTP_USER" $email; Set-EnvValue "MAIL_TO" $email }

$key = Read-Host "Gemini API key (Enter to skip / keep existing)" -AsSecureString
if ($key) {
  $plain = [Runtime.InteropServices.Marshal]::PtrToStringAuto(
    [Runtime.InteropServices.Marshal]::SecureStringToBSTR($key))
  if ($plain) { Set-EnvValue "GEMINI_API_KEY" $plain }
}

$pass = Read-Host "Gmail App Password (Enter to skip / keep existing)" -AsSecureString
if ($pass) {
  $plain = [Runtime.InteropServices.Marshal]::PtrToStringAuto(
    [Runtime.InteropServices.Marshal]::SecureStringToBSTR($pass))
  if ($plain) { Set-EnvValue "SMTP_PASS" ($plain -replace ' ', '') }
}

Write-Host ""
Write-Host "Setup done. Test offline first:  .\.venv\Scripts\python.exe -m jobhunt run --mock --scorer keyword"
Write-Host "Then a real (no-mail) run:       .\run.ps1 -NoSend"
Write-Host "Then the automatic run + mail:   .\run.ps1"
