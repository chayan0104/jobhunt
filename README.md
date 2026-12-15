# Job Agent

A small automatic job-search pipeline for DevOps/SRE roles. It fetches public
ATS listings, applies local filters, optionally screens and drafts matches with
an LLM, and creates an email digest.

It never submits applications.

## How it works

```text
ATS postings + browser-board sweep -> cross-source dedupe -> title/location/freshness filter
-> LLM screening (5-dimension rubric) -> top 5 drafts -> digest + tracker + results/<run-id>/
```

The pipeline uses public Greenhouse, Lever, and Ashby APIs. Seen jobs are
stored locally so they are not included in another digest.

## Broad results (all signed-in boards + 100 target companies)

ATS boards alone only see ~29 companies. For the full picture, the browser
workflow (`/jobhunt-research` skill, ego(lite)) sweeps LinkedIn, Naukri,
Foundit, Shine and Instahyre (Indeed try-once; Cutshort/Wellfound/Hirist/
Glassdoor when signed in) plus the `targets.md` company pages, and its CSV
merges into the **same** run — one ranked list, one digest, duplicates across
sources merged (official URL wins, all source links kept):

```powershell
# 1. Generate the search plan (one Space per board, filters baked into URLs)
.\.venv\Scripts\python.exe -m jobhunt boards --section 1 --out search-links.md

# 2. In Claude Code: /jobhunt-research   (follows search-links.md + targets.md)

# 3. Merge everything into one digest
.\.venv\Scripts\python.exe -m jobhunt run --browser-latest --send
#    boards only:  run --no-ats --browser-latest    |    a specific sweep:
#    run --browser-csv results\<run-id>\AI-Job-Hunt.csv --send
```

See `docs/run-plan.md` for covering the 100 target companies in four runs
(Priority 1 BFSI first). Every job in the email digest gets the full card —
score badge + rubric breakdown (core 4 / experience 2 / seniority 2 /
practical 1 / preferred 1), why it fits, honest gaps, resume bullets,
cover/outreach drafts, and verify-first questions — even when drafting was
skipped, in which case the card says so instead of leaving blank sections.
Undated postings and remote roles with unstated hiring country are
**Needs review** in the CSV/summary, never silently shortlisted.

## Setup

Windows PowerShell:

```powershell
.\setup.ps1
```

Setup creates `.venv`, installs dependencies, creates `.env`, and asks for the
email and API credentials.

## Run

```powershell
.\.venv\Scripts\python.exe -m pytest tests -q
.\.venv\Scripts\python.exe -m jobhunt run --mock --scorer keyword
.\run.ps1 -NoSend
.\run.ps1
```

From Claude Code:

```text
/jobhunt
```

This runs `jobhunt.ps1`, creates missing setup automatically, searches up to 80
new jobs, and sends the digest unless credentials or the email server fail.

- `-Mock` uses bundled jobs and the offline keyword scorer.
- `-NoSend` builds output without sending email.
- `-Limit N` limits the number of jobs sent to the LLM.
- `-BrowserLatest` merges the newest browser sweep (`results/*/AI-Job-Hunt.csv`).
- `-NoAts` runs browser boards only (with `-BrowserLatest`/`-BrowserCsv`).

## Configuration

- `config.yaml`: filters, threshold, limits, board sign-in status, and output paths
- `companies.yaml`: ATS boards to poll
- `targets.md`: 100 company career pages for the browser sweep (`jobhunt targets`)
- `profile.json`: candidate details used for screening and drafting
- `profile.example.json`: fallback for offline/mock runs
- `preferences.md` and `cv.md`: source material for the candidate profile
- `.env`: API keys and Gmail SMTP settings

Secrets and generated state are gitignored.

## Project structure

```text
jobhunt/           Python pipeline (fetch, boards, dedupe, prefilter, llm, digest, report)
tests/             Offline unit tests
tools/             Resume/PDF helper
docs/run-plan.md   Four-run plan for the 100 target companies
search-links.md    Generated board search plan (`jobhunt boards --out ...`)
config.yaml        Filters, thresholds, boards, limits
companies.yaml     ATS boards
targets.md         Company career pages (browser sweep)
run.ps1            Windows run entry point
setup.ps1          One-time environment setup
```

## Commands

| Command | Purpose |
|---|---|
| `python -m jobhunt run --mock --scorer keyword` | Offline smoke test |
| `python -m jobhunt run --send` | Real run with email |
| `python -m jobhunt run --browser-latest --send` | Broad run: ATS + newest browser sweep, one digest |
| `python -m jobhunt boards [--section N] [--out search-links.md]` | ego(lite) search plan per board/title family |
| `python -m jobhunt targets [--section N]` | List targets.md companies by priority section |
| `python -m jobhunt import <research.csv>` | Add a browser sweep to the tracker only |
| `python -m jobhunt profile --resume resume.pdf` | Rebuild `profile.json` |
| `python -m jobhunt applied <job_id>` | Mark a job as applied (after submitting it yourself) |
| `python -m jobhunt followup [--days 7]` | Nudge list: applications quiet for >= N days |
| `python -m jobhunt stats` | Show tracker statistics |

## Development

```powershell
.\.venv\Scripts\python.exe -m pytest tests -q
```
