# jobagent - project context for Claude Code

## What this is
A personal, keyless job-search pipeline run through Claude Code:
**profile -> browser research (skill) + ATS fetch -> dedupe -> prefilter -> score -> draft -> digest -> (optional) email**

It finds, filters, ranks and emails jobs. It **never** applies, submits forms, uploads your CV, messages employers, or solves CAPTCHAs.

## Entry points
- `/jobagent [--mock] [--scorer llm] [--send]`: main command (`.claude/commands/jobagent.md`). Runs the research skill, then the pipeline, then presents results.
- `/delete_earlier_jobs [days]`: deletes old `results/` and `drafts/` run folders (`.claude/commands/delete_earlier_jobs.md`).
- Browser research skill: `.claude/skills/jobagent-research/SKILL.md`.

## Layout
```
jobagent/            Python package (cli, fetch, dedupe, prefilter, matcher, llm, providers,
                     digest, report, store, profile, boards, browser_source, mailer, cleanup, mock, config)
profile.json         candidate profile (built from cv.md, hand-curated fields win)
cv.md                CV source of truth
preferences.md       job and location preferences, board rules, search window
config.yaml          filters, thresholds, board settings, paths
companies.yaml       ATS board slugs (Greenhouse, Lever, Ashby, SmartRecruiters)
search_links.md      generated ego(lite) search plan (python -m jobagent boards)
.env                 SECRETS (gitignored). Never commit, never print.
results/<run-id>/    AI-Job-Hunt.csv (browser), research-log.md, pipeline.csv, summary.md, digest.html
drafts/<run-id>/     application kits for the shortlist
out/digest.html      latest digest preview; out/tracker.csv applied-job tracker
seen.json            non-rejected ATS/browser listings + explicit applied tracker
```

## CLI (run from the project root)
- `python -m jobagent run [--browser-run <RUN_ID>] [--scorer llm] [--send]`
- `python -m jobagent run --mock`: offline dry run with fixtures; never writes seen.json
- `python -m jobagent newrun` / `boards` / `profile --resume cv.md` / `stats`
- `python -m jobagent applied <job_id> --note "..."`: record a job the user applied to
- `python -m jobagent followup --days 7` / `failure --note "..." [--send]`
- `python -m jobagent cleanup --days N [--dry-run]`

On Windows use `.venv\Scripts\python -m jobagent ...` if the venv is not activated.

## Pipeline stages
1. **fetch**: ATS boards (keyless public APIs) plus the browser CSV from `--browser-run`.
2. **dedupe**: same URL, same requisition, or same company+title+location with overlapping description.
3. **prefilter**: title include/exclude regexes, location (India or India-remote), posted within 2 days (undated = Needs review), GCP-only roles dropped.
4. **screen**: deterministic 0-10 rubric (default), or LLM batch screen with deterministic fallback.
5. **draft**: application kit per shortlisted role (cover note, tailored bullets, gaps, recruiter outreach draft for the user to send).
6. **digest**: HTML digest (inline CSS for Gmail), `pipeline.csv`, `summary.md`. Email only with `--send`.

## Security rules (hard)
- NEVER commit `.env` (it contains the Gmail app password). `.env.example` is the only env file in git.
- The agent never applies, submits forms, uploads a CV, messages employers, or solves CAPTCHAs.
- Browser research respects login walls and skips verification checks. It never types passwords or creates accounts.
- Email is only sent with an explicit `--send` flag. `failure` previews unless `--send` is given.
- Mock runs never read or write `seen.json`, and never send email.
- Deletion only touches `results/` and `drafts/` run folders older than N days. It never touches `seen.json`, the tracker, or config.

## Conventions
- All paths use `pathlib` and work on Windows and Unix. Console output is ASCII-safe.
- Thresholds and filters live in `config.yaml`. Change them there, not in Python.
- Keep `preferences.md`, `cv.md` and `profile.json` in sync. Re-run `python -m jobagent profile --resume cv.md` after CV changes.
