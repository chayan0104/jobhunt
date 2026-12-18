---
description: Run the complete automatic job-search pipeline (ATS + browser boards + email)
argument-hint: [--no-send | --mock | --limit N]
allowed-tools: Bash(./jobhunt-all*)
---

Run the complete merged pipeline:

!`./jobhunt-all --scorer keyword $ARGUMENTS`

Report the command result, digest location, shortlist count, and email status.
Do not ask questions or apply to or submit any job.
