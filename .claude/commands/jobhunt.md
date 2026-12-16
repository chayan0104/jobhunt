---
description: Run the complete automatic job-search pipeline (ATS + browser boards + email)
allowed-tools: Bash(*)
---

Run this from the project root. It executes the complete pipeline (fetch, filter, LLM screen, draft, digest, and email delivery via SMTP) across bash, PowerShell, or Claude Code without manual intervention:

```text
./jobhunt.sh
```

With browser sweep option (merges the newest ego(lite) research sweep from `/jobhunt-research` into the same ranked digest):

```text
./jobhunt.sh --browser-latest
```

To run offline in mock mode:
```text
./jobhunt.sh --mock
```

Do not ask the user questions. Do not apply to or submit any job.
Report the command result, digest location, shortlist count, and email status.
