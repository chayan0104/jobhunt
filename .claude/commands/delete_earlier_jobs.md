---
description: Delete fetched job data (results/ and drafts/ run folders). Defaults to deleting all. Keeps seen.json, the tracker and your config.
allowed-tools: Bash(*)
argument-hint: [days|all, default all]
---

# /delete_earlier_jobs

Requested age: `$ARGUMENTS` (if empty, delete all; `all` also deletes all).

Run every command from the project root.

## Steps
1. If `$ARGUMENTS` is empty or `all`, use `--all`.
   If it is a number, it must be a whole number greater than or equal to 0.
   If it is not valid, delete all and say so.
2. Preview first:
   ```
   python -m jobagent cleanup --all --dry-run
   ```
   When `$ARGUMENTS` is a number N, use `--days N` instead of `--all`.
   Show the folders and sizes listed.
3. If the preview lists folders, delete them:
   ```
   python -m jobagent cleanup --all
   ```
   When `$ARGUMENTS` is a number N, use `--days N` instead of `--all`.
   If the user wants the latest run kept, add `--keep <RUN_ID>`.
4. Report what was deleted, and the space freed.

## What is deleted
Only `results/<run-id>/` and `drafts/<run-id>/` folders. With no age argument or `all`, every run folder is deleted. With an explicit N, only folders older than N days are deleted.

## What is never touched
`seen.json` (the dedupe index and the applied tracker), `out/tracker.csv`, `out/digest.html`, `.env`, `config.yaml`, `companies.yaml`, `profile.json`, `cv.md`, `preferences.md`, `search_links.md`, and anything outside `results/` and `drafts/`.

Do not delete files by hand with `rm` or `del`. Always use the cleanup command, which enforces these rules.
