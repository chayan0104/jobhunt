---
description: Run the complete automatic job-search pipeline (ATS + browser boards + email)
argument-hint: [--no-send | --mock | --limit N | --scorer keyword|llm]
allowed-tools: Read(*), Bash(*)
---

Run the complete jobhunt workflow in one command.

**What it does:** browser research on signed-in boards (LinkedIn, Naukri,
Foundit, Shine, Instahyre, Indeed, Cutshort, Wellfound, Hirist, Glassdoor)
via the `jobhunt-research` skill, then merges results with ATS board finds
(Greenhouse/Lever/Ashby/SmartRecruiters from `companies.yaml`), scores every
job against `profile.json`, and emails an HTML digest.

**What it never does:** applies, submits forms, uploads CVs, sends messages to
employers, creates accounts, or solves CAPTCHAs.

If `$ARGUMENTS` contains `--mock`, skip browser research and run the offline
pipeline. Otherwise follow `D:\AI\job-agent\.claude\skills\jobhunt-research\
SKILL.md` — it searches the configured browser boards and writes the latest
research CSV. The skill is instructions, not a background process: execute it
immediately in this turn, do not wait or poll.

Browser research (ego(lite)):

- Open one task space named `jobhunt-research`; no more than five Pages at
  once. Split boards into batches of five, call `task.newPage()` per board,
  run with `Promise.all`, close each Page when its capture is done.
- If a board shows a login wall, verification, or CAPTCHA, skip that board
  and continue. Never enter credentials.
- One search per title family per board before spending extra time anywhere.

Then run the Python pipeline from `D:\AI\job-agent` (use an absolute path,
never `cd` into a run directory):

```
python -m jobhunt run --browser-latest --scorer keyword $ARGUMENTS
```

Substitute `$ARGUMENTS` literally (e.g. `--no-send`, `--mock`, `--limit 10`,
`--scorer llm`). The pipeline prints its own funnel summary; report back the
command result, digest location (`out/digest.html`), shortlist count, and
email status. Do not ask questions or apply to any job.

Tip: prefer `--scorer keyword` (keyless, offline) unless an LLM provider is
configured; use `--scorer llm` only when `DRAFT_PROVIDER`/screen provider
credentials are set.