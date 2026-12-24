---
description: Run the jobagent pipeline - browser research, ATS fetch, filter, rank, application drafts and digest. Never applies.
allowed-tools: Bash(*)
argument-hint: [--mock] [--scorer llm] [--send]
---

# /jobagent

Arguments received: `$ARGUMENTS`

You are the orchestrator for the jobagent pipeline. Run every shell command from the project root (the folder that contains `config.yaml`). Use `python -m jobagent ...` (on Windows, use `.venv\Scripts\python -m jobagent ...` if the venv is not activated).

## Guardrails (hard rules, always)
- NEVER apply, click Apply / Easy Apply, submit any form, upload a CV, message employers or recruiters, or solve CAPTCHAs.
- NEVER type passwords, create accounts, or enter 2FA codes. If a board asks for login or verification, skip that board and report it.
- Email is sent ONLY with an explicit `--send` flag. Use it only if `--send` is in `$ARGUMENTS`, or if the user explicitly says yes after you show the digest.
- Mock runs (`--mock`) must NEVER write `seen.json`. Never combine `--mock` with `--send`.
- Never print the contents of `.env` or any secret.

## Step 0 - Choose the mode
- If `$ARGUMENTS` contains `--mock`: skip Step 1, run `python -m jobagent run --mock` in Step 2 (no `--browser-run`), then go to Step 3.
- Otherwise run Step 1 first.

## Step 1 - Browser research (the `jobagent-research` skill)
Follow `.claude/skills/jobagent-research/SKILL.md` exactly. It creates `results/<RUN_ID>/AI-Job-Hunt.csv` and `results/<RUN_ID>/research-log.md`, and it returns the `RUN_ID`.
If no browser tooling is available, or the browser stage fails, do not stop. Continue with an ATS-only run in Step 2 and say so clearly in your summary.

## Step 2 - Pipeline (deterministic scorer by default)
Run:
```
python -m jobagent run --browser-run <RUN_ID>
```
- Use `--browser-run <RUN_ID>` only if Step 1 wrote the CSV. Otherwise run `python -m jobagent run`.
- Add `--scorer llm` only if `$ARGUMENTS` contains `--scorer llm`.
- Add `--send` only if `$ARGUMENTS` contains `--send`.

The pipeline runs these stages: fetch (ATS boards + browser CSV), dedupe, prefilter (title, location, 2-day window, GCP-only), score (deterministic rubric, or LLM when requested), draft (application kits for the shortlist), digest (HTML plus results files).

## Step 3 - Present results interactively
1. Read `results/<RUN_ID>/summary.md` (for `--mock`, read the newest `results/mock-*/summary.md`).
2. In chat, show:
   - the funnel counts (fetched, duplicates, passed prefilter, scored, shortlisted);
   - the shortlist as a table: score, role, company, location, posted, link, why it fits, gaps;
   - roles marked "Needs review" (undated);
   - boards skipped and why (from `research-log.md`), and any errors.
3. Point to the files:
   - `out/digest.html` (open it in a browser);
   - `drafts/<RUN_ID>/<job_id>.md` (application kits: cover note, tailored bullets, gaps, outreach draft you send yourself);
   - `results/<RUN_ID>/pipeline.csv` (every job and its decision).
4. If `--send` was NOT in `$ARGUMENTS` and the shortlist is not empty, ask once: "Email this digest to MAIL_TO? (yes/no)". Only on an explicit yes, run `python -m jobagent run --browser-run <RUN_ID> --send`.

## On-demand commands (only when the user asks)
- `python -m jobagent boards`: refresh `search_links.md`.
- `python -m jobagent applied <job_id> --note "..."`: record a job the user applied to themselves (this only records it).
- `python -m jobagent followup --days 7`: list applications with no reply for 7+ days (sends nothing).
- `python -m jobagent stats`: tracker summary.
- `python -m jobagent profile --resume cv.md`: refresh profile fields from the CV (hand-edited fields are kept).
- `python -m jobagent failure --note "..."`: preview a FAILED notice. Add `--send` only on explicit request.
- `/delete_earlier_jobs [days]`: delete old fetched data.
