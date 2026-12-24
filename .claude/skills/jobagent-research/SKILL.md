---
name: jobagent-research
description: Browser research stage for jobagent. Searches signed-in job boards (LinkedIn, Naukri, Foundit, Shine, Instahyre, Indeed, Cutshort, Wellfound, Hirist, Glassdoor) for DevOps, SRE, platform and cloud-infrastructure roles posted in the last 2 days, then writes results/<run-id>/AI-Job-Hunt.csv. Use during /jobagent or when the user asks for a browser job search. Read-only: never applies, submits forms, uploads files, messages anyone, logs in, or solves CAPTCHAs.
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
6. If a board shows that the user has already applied to a role, record the row with Notes `Already applied`. The pipeline excludes it.
7. Do not drop a recent, relevant listing just because you did not open it. Keep it with Posted `Needs review`.
8. Respect the 90-minute total budget. Stop early when it is reached and say so.
9. Write only the two files in `results/<RUN_ID>/`. Do not write anywhere else.

## Workflow
1. Run `python -m jobagent newrun`. It prints `RUN_ID` and creates `results/<RUN_ID>/`.
2. Run `python -m jobagent boards` to refresh `search_links.md`. Read it.
3. Open ONE ego(lite) Space per source, in this priority order:
   LinkedIn, Naukri, Foundit, Shine, Instahyre, Indeed, Cutshort, Wellfound, Hirist, Glassdoor India.
   Each board stays in its own Space so its sign-in is isolated. Cutshort, Wellfound, Hirist and Glassdoor: search only if the user is signed in there. If not, record `skipped: not signed in`.
4. Pass 1, the per-source minimum: on every board, run every row marked `Minimum = yes` (one search per title family). Finish this pass on all boards before extra time goes to any one board.
5. Pass 2, extra time: run the remaining rows in the same board order while the budget lasts.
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
   - Source: one of `LinkedIn`, `Naukri`, `Foundit`, `Shine`, `Instahyre`, `Indeed`, `Cutshort`, `Wellfound`, `Hirist`, `Glassdoor`.
   - Notes: short. Examples: `JD: AWS EKS, Terraform, Jenkins; 4-8 yrs`, `Needs review`, `Already applied`.
9. Write `results/<RUN_ID>/research-log.md` with one section per board:
   - status: `done`, `partial`, or `skipped: <reason>`;
   - searches run, listings recorded, minutes spent;
   - anything the user should know (for example, a verification prompt that stopped the board).
10. Report back to the caller: the `RUN_ID`, row counts per board, and every skipped board with its reason. Then stop. Do not run the pipeline yourself. The `/jobagent` command does that in its next step.

## Output checklist
- `results/<RUN_ID>/AI-Job-Hunt.csv` exists, uses the exact header, and has no duplicate URLs.
- `results/<RUN_ID>/research-log.md` exists and covers every board in the plan.
- Nothing was applied to, submitted, uploaded, or sent.
