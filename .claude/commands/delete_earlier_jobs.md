---
description: Delete older fetched job data (results/ and drafts/ run folders). Keeps seen.json, the tracker and your config.
allowed-tools: Bash(*)
argument-hint: [days, default 7]
---

# /delete_earlier_jobs

Requested age in days: `$ARGUMENTS` (if empty, use 7).

Run every command from the project root.

## Steps
1. Validate the number of days. It must be a whole number greater than or equal to 0. If it is not, use 7 and say so.
2. Preview first:
   ```
   python -m jobagent cleanup --days <N> --dry-run
   ```
   Show the folders and sizes listed.
3. If the preview lists folders, delete them:
   ```
   python -m jobagent cleanup --days <N>
   ```
   If the user wants the latest run kept, add `--keep <RUN_ID>`.
4. Report what was deleted, and the space freed.

## What is deleted
Only `results/<run-id>/` and `drafts/<run-id>/` folders whose run time is older than N days. That is fetched job data: browser CSVs, research logs, pipeline CSVs, summaries, digest copies and application drafts.

## What is never touched
`seen.json` (the dedupe index and the applied tracker), `out/tracker.csv`, `out/digest.html`, `.env`, `config.yaml`, `companies.yaml`, `profile.json`, `cv.md`, `preferences.md`, `search_links.md`, and anything outside `results/` and `drafts/`.

Do not delete files by hand with `rm` or `del`. Always use the cleanup command, which enforces these rules.
