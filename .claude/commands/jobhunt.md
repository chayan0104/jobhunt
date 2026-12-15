---
description: Run the complete automatic job-search pipeline (ATS + browser boards)
allowed-tools: Bash(powershell.exe:*)
---

Run this from the project root. Broad mode merges the newest ego(lite) browser
sweep (LinkedIn/Naukri/Foundit/Shine/Instahyre, from /jobhunt-research) into
the same ranked digest when one exists:

```text
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\jobhunt.ps1 -BrowserLatest
```

If no `results/*/AI-Job-Hunt.csv` exists yet, run the plain ATS pipeline
instead (drop `-BrowserLatest`) and say the browser boards were not swept.

Do not ask the user questions. Do not apply to or submit any job.
Report the command result, digest location, shortlist count, and any errors.
