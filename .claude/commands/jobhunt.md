---
description: Run the complete automatic job-search pipeline (ATS + browser boards + email)
argument-hint: [--no-send | --mock | --limit N]
allowed-tools: Skill(jobhunt-research), Skill(ego-browser), Bash(*)
---

Run the complete jobhunt workflow in one command.

If `$ARGUMENTS` contains `--mock`, skip browser research and run the offline
pipeline. Otherwise invoke the `jobhunt-research` skill now. It searches the
configured browser boards and writes the latest research CSV.

The skill is instructions, not a background process. Do not say it is launching,
do not wait for it, and do not poll for a result. Load `ego-browser`, execute
the browser research instructions immediately, and continue in the same turn.

If a board is blocked by login, verification, or CAPTCHA, skip that board and
continue. Never enter credentials or solve verification.

Then run:

```text
./jobhunt-all --scorer keyword $ARGUMENTS
```

Use the pipeline's printed output as the result. Do not inspect files with
relative `cd` commands. If a file must be read, use an absolute path under
`D:\AI\job-agent` and never change the shell's working directory into
`results\<run-id>`.

Report the command result, digest location, shortlist count, and email status.
Do not ask questions or apply to or submit any job.
