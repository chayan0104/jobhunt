# Merged Job Hunt Pipeline

A unified command that runs the complete job search pipeline in one step:
browser research → ATS fetch → filtering → screening → drafting → email.

## Scripts

| Script | Purpose | Speed |
|--------|---------|-------|
| `./jobhunt` | ATS fetch + LLM screening + email | ~2-5 min |
| `./jobhunt-fast` | ATS + keyword only | ~60 seconds (no LLM) |
| `./jobhunt-all` | Full pipeline with browser research | ~90-120 min |
| `./jobhunt-all.ps1` | PowerShell version (Windows) | Same as jobhunt-all |

## Usage

```bash
# Full run: browser research + ATS + email
./jobhunt-all

# Claude CLI: same full run, no AI API key needed
claude -p "/jobhunt"

# Claude CLI with an option
claude -p "/jobhunt --no-send"

# Full run without email (digest saved to disk)
./jobhunt-all --no-send

# Offline test mode (fixtures only, no network)
./jobhunt-all --mock

# Cap at N jobs (for tuning)
./jobhunt-all --limit 10

# Quick ATS-only run (no browser, no LLM, fast)
./jobhunt-fast --send
```

The `/jobhunt` Claude command uses deterministic matching and forwards its
arguments to `jobhunt-all`, so `/jobhunt --mock`, `/jobhunt --no-send`, and
`/jobhunt --limit 10` work from Claude CLI without an AI API key. If no browser
research CSV exists yet, the full run continues with the configured ATS boards
instead of stopping.

## Speed Optimizations

Configurable in `config.yaml`:

| Setting | Default | Optimal |
|---------|---------|---------|
| `screen_batch_size` | 16 | 16 (fewer LLM calls) |
| `screen_jd_chars` | 800 | 800 (smaller payloads) |
| `max_workers` | 12 | 12 (parallel fetches) |

The default scorer is deterministic and needs no API key. Optional AI scoring
can be enabled explicitly with `--scorer llm`; providers are set in `.env`:
```bash
SCREEN_PROVIDER=groq        # Cheap screening
SCREEN_MODEL=llama-3.3-70b-versatile
DRAFT_PROVIDER=anthropic    # Quality drafting
DRAFT_MODEL=claude-sonnet-5
```

## Phases

1. **Browser Research** (`/jobhunt-research` skill)
   - ego(lite) automation of LinkedIn, Naukri, Foundit, Shine, Instahyre
   - Writes `results/<run-id>/AI-Job-Hunt.csv`

2. **ATS Fetch**
   - Greenhouse, Lever, Ashby, SmartRecruiters
   - Parallel requests, two-phase (list → hydrate after filter)

3. **Prefilter** (free, deterministic)
   - Title/location/skill filters from `preferences.md`
   - GCP-without-AWS exclusion
   - Age filter (last 14 days)

4. **Screening** (LLM)
   - Batched inference (16 jobs per call)
   - Fallback to deterministic matcher on failure

5. **Drafting** (LLM)
   - One call per shortlisted role (top 5)
   - Cover note + outreach note

6. **Digest + Email**
   - HTML digest in `out/digest.html`
   - SMTP via Gmail (app password)

## Integration Notes

- After running `/jobhunt-research`, the next step is automatic
- `.env` handles all secrets (SMTP, LLM keys)
- Seen store (`seen.json`) tracks applied jobs across sources