---
description: Run the complete automatic job-search pipeline (ATS + browser boards + email)
argument-hint: [--no-send | --mock | --limit N]
allowed-tools: Skill(jobhunt-research), Skill(ego-browser), Bash(./jobhunt-all*)
---

Run the complete jobhunt workflow in one command.

If `$ARGUMENTS` contains `--mock`, skip browser research and run the offline
pipeline. Otherwise invoke the `jobhunt-research` skill now. It searches the
configured browser boards and writes the latest research CSV.

Then run:

```text
./jobhunt-all --scorer keyword $ARGUMENTS
```

Report the command result, digest location, shortlist count, and email status.
Do not ask questions or apply to or submit any job.
