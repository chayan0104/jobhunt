# jobagent

A personal, **keyless** job-search pipeline that runs through **Claude Code**.
It finds, filters, ranks and emails jobs. It **never** applies, submits forms, uploads your CV, messages employers, or solves CAPTCHAs.

You type `/jobagent` in Claude Code. Claude runs the browser research on your signed-in job boards, then the Python pipeline, then shows you the shortlist and asks whether to email it.

## How it works

```
/jobagent
  1. jobagent-research skill  -> browser search (signed-in boards) -> results/<run-id>/AI-Job-Hunt.csv
  2. python -m jobagent run   -> ATS boards + browser CSV -> dedupe -> prefilter -> score -> draft -> digest
  3. Claude presents the shortlist in chat and asks: email it? (only then: --send)
```

The default scorer is deterministic and needs **no API key**. An optional LLM scorer is available with `--scorer llm`.

## 1. Setup

Requires Python 3.10+.

**Windows (PowerShell)**
```powershell
cd D:\AI\job-agent
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

**macOS / Linux**
```bash
cd ~/job-agent
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Then edit `.env` only if you want email. Keep it private. **Never commit `.env`.**
For Gmail, create an **app password** (Google Account > Security > 2-Step Verification > App passwords) and put it in `SMTP_PASS`. Do not use your normal password.

## 2. Configure

| File | What it controls |
|---|---|
| `cv.md` | Your CV, the source of truth. |
| `profile.json` | Structured profile (name, title, years, skills, target titles). Rebuild from the CV with `python -m jobagent profile --resume cv.md`. Hand-edited fields are kept. |
| `preferences.md` | Target roles, locations, the 2-day window, board rules, time budget. Its "Target roles" line drives the search plan. |
| `config.yaml` | Title include/exclude regexes, locations, `max_age_days`, GCP rule, score threshold, digest cap, board settings, paths. Tune `filters` first. |
| `companies.yaml` | ATS board slugs (Greenhouse, Lever, Ashby, SmartRecruiters). Add a company with one line. |

Run `python -m jobagent boards` after editing `preferences.md` or `profile.json`. It regenerates `search_links.md`, the per-board search plan.

## 3. Run it with Claude Code (primary)

Open the project folder in Claude Code, then:

```
/jobagent                 # full run: browser research + pipeline + interactive results
/jobagent --board-search  # deterministic browser automation for six boards; no LLM browsing
/jobagent --code-only     # code-only ATS search; no browser/LLM job search
/jobagent --mock          # offline dry run with bundled fixtures (no browser, no network)
/jobagent --scorer llm    # use an LLM for screening (needs a key in .env)
/jobagent --send          # also email the digest once the run finishes
/delete_earlier_jobs 7    # delete results/ and drafts/ folders older than 7 days
```

On Windows, `/jobagent --mock` uses `.venv\Scripts\python.exe` when available,
then `py -3.11`, then `python`. If none works, it falls back to WSL's
`python3`. A Windows virtual environment can be recreated with:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Claude will:
1. run the `jobagent-research` skill. It opens one signed-in browser Space per board and searches LinkedIn, Naukri, Foundit, Shine, Hirist, and Indeed in parallel. It does one search per title family per board first, then uses extra time. It skips login walls, verification checks, and already-applied listings.
2. run `python -m jobagent run --browser-run <RUN_ID>`;
3. show you the funnel, the shortlist table (score, role, company, link, why, gaps), "Needs review" items and skipped boards;
4. ask once: "Email this digest?" Email is sent only on your explicit yes.

Outputs:
- `out/digest.html`: open in a browser (it is also the Gmail-ready email body).
- `results/<run-id>/`: `AI-Job-Hunt.csv` (browser rows), `research-log.md`, `pipeline.csv` (every job and why it was kept or dropped), `summary.md`.
- `drafts/<run-id>/<job_id>.md`: application kits for the shortlist (cover note, tailored bullets, gaps, a recruiter outreach draft **for you to send yourself**).

## 4. Command reference (standalone CLI)

All commands run from the project root.

| Command | Purpose |
|---|---|
| `python -m jobagent run` | Daily pipeline: ATS boards only, deterministic scorer. |
| `python -m jobagent run --code-only` | ATS-only compatibility mode; skips browser research. |
| `/jobagent --board-search` | Run project-controlled browser automation across LinkedIn, Naukri, Foundit, Shine, Hirist and Indeed. |
| `/jobagent --code-only` | Skip browser research and use only the project's keyless public ATS adapters. |
| `python -m jobagent run --browser-run <RUN_ID>` | Also merge `results/<RUN_ID>/AI-Job-Hunt.csv`. |
| `python -m jobagent run --mock` | Offline dry run with fixtures. Never writes `seen.json`. |
| `python -m jobagent run --scorer llm` | LLM batch screen (falls back to deterministic if the LLM fails). |
| `python -m jobagent run --send` | Email the digest (needs SMTP settings in `.env`). |
| `python -m jobagent email --run-id <RUN_ID> --send` | Email an existing saved digest exactly once without rerunning the pipeline. |
| `python -m jobagent run --no-ats` | Browser CSV only. |
| `python -m jobagent newrun` | Create `results/<run-id>/` and print the id (used by the research skill). |
| `python -m jobagent profile --resume cv.md` | Build or refresh `profile.json` (`--replace` lets extracted values win). |
| `python -m jobagent boards` | Regenerate `search_links.md`. |
| `python -m jobagent applied <job_id> --note "..."` | Record a job **you** applied to. This is the only way a job enters the tracker. |
| `python -m jobagent followup --days 7` | Nudge list for applications with no reply. Sends nothing. |
| `python -m jobagent stats` | Tracker summary. |
| `python -m jobagent failure --note "..."` | Preview a FAILED notice. Add `--send` to email it. |
| `python -m jobagent cleanup --days 7 [--dry-run] [--keep <RUN_ID>]` | Delete old `results/` and `drafts/` folders. |

`--board-search` requires `ego-browser` on PATH. It uses deterministic DOM extraction,
not an LLM, and records a per-board status. A board is skipped when login or
verification is required; Naukri is currently skipped when its public API returns
reCAPTCHA. The project never attempts to solve CAPTCHA or verification.

`--scorer llm` uses the configured provider for batch screening. Provider calls retry
HTTP 429/5xx responses and timeouts with exponential backoff, honoring `Retry-After`
when present. Tune the retry and timeout values in `config.yaml`.

LLM application drafts are opt-in because each shortlist item is a separate call.
Keep `draft_with_llm: false` for fast deterministic drafts, or set it to `true` when
you want one LLM draft per shortlisted role.

Job ids are shown in `pipeline.csv` and in the digest run output.

## 5. Scoring and filters (what decides the shortlist)

1. **Prefilter (free, deterministic):** the title must match an include regex and no exclude regex (for example, managers, frontend, QA, ML, and AI-platform titles are out). The location must be on your list or India-eligible remote. Remote roles restricted to another country are out. Postings older than `max_age_days` (2) are out. Undated postings are kept as **Needs review**. GCP-primary roles (GCP named, AWS never mentioned) are out.
2. **Score (0-10):** weighted rubric over title fit, stack overlap (AWS, EKS, Kubernetes, Terraform, CI/CD, DevSecOps, observability, Linux), years asked (your band is 4-8), BFSI/fintech domain, location and work arrangement. Weights are in `config.yaml > scoring.weights`. Contract and internship wording costs points.
3. **Shortlist:** score >= `score_threshold` (6.0), capped at `max_per_digest` (8).

Dedupe: the same listing from ATS and browser sources is merged by URL, requisition id, or company + title + location + description overlap.

## 6. Security and safety

- The pipeline has no code path that applies, submits, uploads, or messages. `/jobagent` tells Claude the same rules.
- Browser research reads listings only. It never types passwords, creates accounts, solves CAPTCHAs, or clicks Apply.
- Email requires `--send`. `failure` previews unless `--send` is given.
- `--mock` never reads or writes `seen.json` and never sends email.
- `seen.json` holds every non-rejected ATS/browser listing plus the applied tracker. Prefilter-rejected listings are omitted. Only `applied <job_id>` adds to the tracker.
- `cleanup` deletes only old `results/` and `drafts/` run folders. It never touches `seen.json`, `out/tracker.csv`, `.env`, or your config and CV files.
- `.gitignore` excludes `.env`, `seen.json`, `results/`, `drafts/`, `out/` and `.venv/`.

## 7. Troubleshooting

- **`profile.json not found`**: run `python -m jobagent profile --resume cv.md`.
- **`Email is not configured`**: fill `SMTP_HOST`, `SMTP_USER`, `SMTP_PASS` and `MAIL_TO` in `.env`. Use a Gmail app password.
- **Many ATS board errors**: a company slug changed or the board is empty. Disable it with `enabled: false` in `companies.yaml`. Errors are listed in `summary.md`.
- **Empty digest**: lower `score_threshold` (try 5.5) or widen `locations`. Check `pipeline.csv` for the reject reason of each job.
- **`seen.json is not valid JSON`**: the tool refuses to overwrite it. Move the file aside, then re-run.
- **Windows console shows odd characters**: output is ASCII-safe. HTML and CSV files are UTF-8.

## Project layout

```
jobagent/            Python package (cli, fetch, dedupe, prefilter, matcher, llm, providers,
                     digest, report, store, profile, boards, browser_source, mailer, cleanup, mock, config)
tests/               pytest suite (offline; no network, no real seen.json)
.claude/commands/    jobagent.md, delete_earlier_jobs.md
.claude/skills/      jobagent-research/SKILL.md
config.yaml          filters, thresholds, boards, paths
companies.yaml       ATS slugs
preferences.md       job preferences and board rules
profile.json         candidate profile (from cv.md)
cv.md                CV source of truth
CLAUDE.md            project context Claude Code reads automatically
.env.example         template for secrets (copy to .env, never commit .env)
```

## Tests

```bash
python -m pytest
```

Tests run offline. They use a temporary copy of the config, so they never touch your real `seen.json`, `results/` or `drafts/`.
