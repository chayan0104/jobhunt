---
description: Run the complete automatic job-search pipeline (ATS + browser boards + email)
allowed-tools: Bash(*)
---

Run this from the project root. It executes the complete merged pipeline (browser research + ATS fetch + LLM screen + draft + digest + email delivery via SMTP) across bash, PowerShell, or Claude Code without manual intervention:

```text
./jobhunt-all
```

With email suppressed (digest stays on disk):
```text
./jobhunt-all --no-send
```

Offline/mock test (no network, keyword scorer):
```text
./jobhunt-all --mock
```

Just ATS + keyword filter (skip browser research, fastest):
```text
./jobhunt-all --quick
```

Do not ask the user questions. Do not apply to or submit any job.
Report the command result, digest location, shortlist count, and email status.

Do not ask the user questions. Do not apply to or submit any job.
Report the command result, digest location, shortlist count, and email status.
