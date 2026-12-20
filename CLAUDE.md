# Job Hunt — Claude Code project context

## What this is
A personal, keyless job-search agent pipeline:
**profile → fetch (ATS boards + browser research) → prefilter → match/score → digest → email**

It finds, filters, ranks and emails jobs. It **never** applies, submits forms,
uploads your CV, sends messages, or solves CAPTCHAs.

## Root directory layout
```
D:\AI\job-agent\
├── jobhunt/            # Python package (the pipeline)
│   ├── cli.py          # CLI entry — python -m jobhunt <command>
│   ├── __main__.py     # calls cli.main()
│   ├── fetch.py        # ATS adapters (Greenhouse, Lever, Ashby, SmartRecruiters), Job dataclass
│   ├── matcher.py      # Deterministic 5-dimension 0-10 rubric scorer
│   ├── dedupe.py       # Cross-source dedupe (URL / requisition / title+location+description overlap)
│   ├── prefilter.py    # Free deterministic filter (title, location, age, GCP-only, India-remote hint)
│   ├── llm.py          # LLM screen/draft layer + provider-agnostic clients
│   ├── providers.py    # Anthropic/Gemini/OpenAI-compatible/Groq/Ollama providers
│   ├── digest.py       # HTML digest builder (inline CSS for Gmail)
│   ├── report.py       # results/<run-id>/ CSV + summary.md writer
│   ├── store.py        # seen.json tracker; is_applied_job(); mark_applied(); export_csv()
│   ├── profile.py      # Resume → profile.json extraction
│   ├── boards.py       # ego(lite) search plan builder per board
│   ├── browser_source.py # Reads results/*/AI-Job-Hunt.csv back into Job objects
│   ├── mailer.py       # SMTP email sender (Gmail app password)
│   └── mock.py         # Offline test fixtures
├── profile.json        # Candidate profile (Chayan Samanta, DevOps, 5 years)
├── profile.example.json
├── cv.md               # CV source of truth
├── preferences.md      # Job/location preferences
├── config.yaml         # Filters, thresholds, board settings, output paths
├── companies.yaml      # 20+ company ATS slugs
├── .env                # Gmail SMTP (SENSITIVE — gitignored, NEVER commit)
├── .env.example
├── pyproject.toml      # Project metadata + pytest config (testpaths = tests)
├── requirements.txt
├── README.md           # User-facing run instructions
└── .claude/            # Claude Code integration
    ├── commands/jobhunt.md        # /jobhunt slash command
    ├── commands/delete_earlier_jobs.md
    └── skills/jobhunt-research/SKILL.md  # browser research stage
```

## CLI entry points (run from D:\AI\job-agent)
- `python -m jobhunt run`          — daily pipeline (ATS + email)
- `python -m jobhunt run --mock`   — offline dry run with bundled fixtures
- `python -m jobhunt run --scorer llm`  — LLM screen instead of deterministic
- `python -m jobhunt run --send`   — actually email the digest
- `python -m jobhunt profile --resume cv.md`  — build profile.json from resume
- `python -m jobhunt boards`       — ego(lite) search plan for signed-in boards
- `python -m jobhunt applied <job_id>`  — mark a job as applied
- `python -m jobhunt followup --days 7`   — nudge list for quiet applications
- `python -m jobhunt stats`        — tracker summary
- `python -m jobhunt failure --note "..."`  — email a FAILED notice
- `/jobhunt`  — Claude Code slash command (runs research skill + keyword pipeline)

## Pipeline stages (cli.py cmd_run)
1. **fetch** — ATS boards (Greenhouse/Lever/Ashby/SmartRecruiters) + optional browser CSV merge
2. **prefilter** — deterministic title/location/age/GCP filter (free, no LLM)
3. **screen** — deterministic keyword scorer or LLM screen (batched, with deterministic fallback)
4. **draft** — LLM application kit for shortlist (cover note, bullets, gaps, outreach)
5. **digest** — HTML digest + results CSV + summary.md, optionally emailed

## Environment
- Python 3.10+, venv at `.venv\`
- `requirements.txt`: requests, PyYAML, pypdf, anthropic, pytest
- `.env` (gitignored): `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`, `MAIL_TO`
- No AI API key required for the default (deterministic) scorer

## Security boundaries (hard rules)
- **NEVER commit `.env`** — it contains the actual Gmail app password
- The agent never applies, submits forms, uploads CV, sends messages, or solves CAPTCHAs
- Browser research respects login walls and skips CAPTCHAs
- Mock runs never write to the `seen.json` dedupe store

## Outputs
- `out/digest.html` — digest preview
- `out/tracker.csv` — application tracker
- `results/<run-id>/` — browser and ATS results (`AI-Job-Hunt.csv`, `summary.md`)
- `drafts/<run-id>/` — drafted application kits
- `seen.json` — dedupe index + application tracker (only explicitly applied jobs)

## Claude Code integration notes
- The `/jobhunt` slash command lives at `.claude\commands\jobhunt.md`
- Browser research uses the `jobhunt-research` skill at `.claude\skills\jobhunt-research\`
- All paths under `D:\AI\job-agent\` should be referenced as **absolute paths** in commands
- The global `CLAUDE.md` at `C:\Users\mecha\.claude\CLAUDE.md` governs context compaction