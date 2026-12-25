---
name: jobagent
description: Run the jobagent pipeline - browser research, ATS fetch, filter, rank, application drafts and digest. Never applies.
argument-hint: "[--board-search] [--code-only] [--mock] [--scorer llm] [--send]"
agent: agent
---

# Run the jobagent pipeline

The text supplied after `/jobagent` contains the arguments. Use it to decide whether to run mock mode, request LLM scoring, or send email.

You are the orchestrator for the jobagent pipeline. Run every shell command from the project root (the folder that contains `config.yaml`).

## Runtime selection

Do not run a chained runtime-probe command. Run exactly one simple command per tool call, with no redirection or shell control operators.

1. On Windows, run `.venv/Scripts/python.exe -m jobagent ...` directly. Use `.\.venv\Scripts\python.exe` only when the shell is PowerShell.
2. If that command reports that the executable is missing, run `py -3.11 -m jobagent ...` as a separate tool call.
3. If `py` is missing, run `python -m jobagent ...` as a separate tool call.
4. If none works, run a separate WSL command:
   ```
   wsl.exe --cd "$PWD" --exec bash -lc "python3 -m jobagent ..."
   ```
5. Do not install Python or packages without the user's approval.

Use the working command consistently for every pipeline invocation in this run.

## Guardrails (hard rules, always)

- NEVER apply, click Apply / Easy Apply, submit any form, upload a CV, message employers or recruiters, or solve CAPTCHAs.
- NEVER type passwords, create accounts, or enter 2FA codes. If a board asks for login or verification, skip that board and report it.
- Email is sent ONLY with an explicit `--send` flag. Use it only if `--send` is in the supplied arguments, or if the user explicitly says yes after you show the digest.
- Mock runs (`--mock`) must NEVER write `seen.json`. Never combine `--mock` with `--send`.
- Never print the contents of `.env` or any secret.

## Step 0 - Choose the mode

- If the supplied arguments contain `--mock`: skip Step 1, run the resolved Python command with `-m jobagent run --mock` in Step 2 (no `--browser-run`), then go to Step 3.
- If the supplied arguments contain `--board-search`: skip Step 1 and run `<PYTHON> -m jobagent run --board-search` in Step 2.
- If the supplied arguments contain `--code-only`: skip Step 1 and run the code-only pipeline in Step 2.
- Otherwise run Step 1 first.

## Step 1 - Browser research (the `jobagent-research` skill)

Do not launch a background task or subagent for browser research. Run the browser stage in the current session and wait for it to finish before Step 2.

1. Run `ego-browser skill` as a separate terminal tool call.
2. If that command succeeds, read `.claude/skills/jobagent-research/SKILL.md` and follow it exactly. Use the ego-browser CLI from the skill guide; do not require a browser MCP tool or a Skill tool.
3. If `ego-browser skill` fails because `ego-browser` is missing, continue with an ATS-only run in Step 2 and say so clearly in your summary.
4. If the browser stage fails after ego-browser is available, do not stop. Continue with ATS-only and report the browser error.

The browser stage creates `results/<RUN_ID>/AI-Job-Hunt.csv` and `results/<RUN_ID>/research-log.md`, and returns the `RUN_ID`.
After the browser stage, verify that `results/<RUN_ID>/AI-Job-Hunt.csv` exists. If the browser stage did not return a RUN_ID, find the newest `results/*/AI-Job-Hunt.csv` folder and use that folder name as `BROWSER_RUN_ID`.
Do not proceed to Step 2 without a verified browser CSV unless the browser stage failed.

## Step 2 - Pipeline (deterministic scorer by default)

Run the resolved Python command:

```
<PYTHON> -m jobagent run --browser-run <BROWSER_RUN_ID> --run-id <BROWSER_RUN_ID>
```

- If Step 1 produced a verified browser CSV, always use both `--browser-run <BROWSER_RUN_ID>` and `--run-id <BROWSER_RUN_ID>`. The pipeline output must reuse the browser run folder.
- If Step 1 failed or the supplied arguments contain `--code-only`, run `<PYTHON> -m jobagent run` for code-only ATS search.
- Add `--scorer llm` only if the supplied arguments contain `--scorer llm`.
- Add `--send` only if the supplied arguments contain `--send`.

The pipeline runs these stages: fetch (ATS boards + browser CSV), dedupe, prefilter (title, location, 2-day window, GCP-only), score (deterministic rubric, or LLM when requested), draft (application kits for the shortlist), digest (HTML plus results files).

`--code-only` is the recommended mode when the Claude CLI/app is hitting provider limits.
It uses the project's keyless public ATS adapters and does not invoke browser research or
an LLM for job-board search. LLM scoring remains optional with `--scorer llm`.

`--board-search` uses project-controlled browser automation for LinkedIn, Naukri,
Foundit, Shine, Hirist and Indeed. It does not ask an LLM to browse or interpret the
boards, and it skips login/CAPTCHA pages without attempting to solve them.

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
4. If `--send` was NOT in the supplied arguments and the shortlist is not empty, ask once: "Email this digest to MAIL_TO? (yes/no)". Only on an explicit yes, run `python -m jobagent email --run-id <PIPELINE_RUN_ID> --send`. Never rerun the pipeline to send an existing digest.

## On-demand commands (only when the user asks)

- `python -m jobagent boards`: refresh `search_links.md`.
- `python -m jobagent applied <job_id> --note "..."`: record a job the user applied to themselves (this only records it).
- `python -m jobagent followup --days 7`: list applications with no reply for 7+ days (sends nothing).
- `python -m jobagent stats`: tracker summary.
- `python -m jobagent profile --resume cv.md`: refresh profile fields from the CV (hand-edited fields are kept).
- `python -m jobagent failure --note "..."`: preview a FAILED notice. Add `--send` only on explicit request.
- `/delete_earlier_jobs [days]`: delete old fetched data.
