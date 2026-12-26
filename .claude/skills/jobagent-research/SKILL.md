---
name: jobagent-research
description: Browser research stage for jobagent. Searches LinkedIn, Naukri, Foundit, Shine, Hirist and Indeed in parallel for DevOps, SRE, platform and cloud-infrastructure roles posted in the last 2 days, then writes results/<run-id>/AI-Job-Hunt.csv. Use during /jobagent or when the user asks for a browser job search. Read-only: never applies, submits forms, uploads files, messages anyone, logs in, or solves CAPTCHAs.
---

# jobagent-research (browser stage)

This skill produces the browser-sourced rows that `python -m jobagent run --browser-run <RUN_ID>` merges with the ATS results. You browse and read. You never act on a listing.

## Inputs
- `preferences.md`: target roles, locations, the 2-day posting window, board rules, time budget (90 minutes), source priority.
- `search_links.md`: the per-board search plan. Refresh it first with `python -m jobagent boards`.
- `profile.json`: target titles and skills, used only for fit notes in the Notes column.

## Hard rules (never break these)
1. NEVER apply. Do not click Apply, Easy Apply, Quick Apply or any equivalent button.
2. NEVER submit forms, upload a CV, send messages, send InMails or connection requests, or click "notify me" or "follow" style actions.
3. NEVER type passwords, create accounts, or enter verification or 2FA codes.
4. Login wall, CAPTCHA, Cloudflare or any verification check: stop on that board. Record it in `research-log.md` as `skipped: login required` or `skipped: verification required`, then move on. Do not try to solve it.
5. Indeed: one attempt only. If a Cloudflare or CAPTCHA check appears, stop Indeed.
6. If a board shows that the user has already applied to a role, skip it completely. Do not write it to the CSV.
7. Do not drop a recent, relevant listing just because you did not open it. Keep it with Posted `Needs review`.
8. Respect the 90-minute total budget. Stop early when it is reached and say so.
9. Write only the two files in `results/<RUN_ID>/`. Do not write anywhere else.

## Workflow
1. Run `python -m jobagent newrun`. It prints `RUN_ID` and creates `results/<RUN_ID>/`.
2. Run `python -m jobagent boards` to refresh `search_links.md`. Read it.
3. Open ONE ego(lite) Space per source and search all six sources in parallel:
   LinkedIn, Naukri, Foundit, Shine, Hirist, Indeed.
   Each board stays in its own Space so its sign-in is isolated. Issue six separate Bash tool calls in one parallel tool batch, one browser round per source. Do not use shell `&`; do not wait for one board before starting the next.
4. Pass 1, the per-source minimum: on every board, run every row marked `Minimum = yes` (one search per title family). Run the minimum searches concurrently across boards.
5. Pass 2, extra time: after the minimum pass, run remaining rows concurrently across boards while the budget lasts.
6. For each search, inspect every listing posted within the window:
   - LinkedIn: the `past 2 days` filter is already in the link.
   - Naukri, Foundit, Shine: sort by freshest first. Stop paging once listings are older than 2 days.
   - Keep: posted within 2 days, or undated (`Needs review`).
   - Open each kept listing and read the key stack and experience line for Notes (keep Notes under 300 characters).
   - Skip rows that are obviously out of scope (management, frontend, QA, data or ML roles). Mark GCP-primary roles (GCP named, AWS not mentioned) with Notes `GCP-primary`. The pipeline also filters these, so this step only saves effort.
7. De-duplicate within the CSV by URL.
8. Write `results/<RUN_ID>/AI-Job-Hunt.csv` with this exact header line:
   `Title,Company,Location,URL,Source,Posted,Notes`
   - Quote any field that contains a comma or a quote, and double the inner quotes.
   - Posted: `YYYY-MM-DD` when known. Otherwise `Needs review`. Relative text such as `2 days ago` is also accepted.
   - Source: one of `LinkedIn`, `Naukri`, `Foundit`, `Shine`, `Hirist`, `Indeed`.
   - Notes: short. Examples: `JD: AWS EKS, Terraform, Jenkins; 4-6 yrs`, `Needs review`.
9. Write `results/<RUN_ID>/research-log.md` with one section per board:
   - status: `done`, `partial`, or `skipped: <reason>`;
   - searches run, listings recorded, minutes spent;
   - anything the user should know (for example, a verification prompt that stopped the board).
10. Report back to the caller: the `RUN_ID`, row counts per board, and every skipped board with its reason. Then stop. Do not run the pipeline yourself. The `/jobagent` command does that in its next step.

## Output checklist
- `results/<RUN_ID>/AI-Job-Hunt.csv` exists, uses the exact header, and has no duplicate URLs.
- `results/<RUN_ID>/research-log.md` exists and covers every board in the plan.
- Nothing was applied to, submitted, uploaded, or sent.
