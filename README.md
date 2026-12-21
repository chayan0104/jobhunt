# Job Hunt

A personal job-search pipeline for Windows that finds relevant roles, filters
and ranks them, and produces a review-ready digest.

The pipeline searches configured ATS providers and signed-in browser boards,
then combines the results into one ranked shortlist. It **never** applies,
submits forms, uploads a CV, sends messages, creates accounts, or solves
CAPTCHAs.

## How it works

1. **Search** configured ATS companies and optional browser research CSVs.
2. **Filter** by title, location, posting age, and cloud-provider constraints.
3. **Match** jobs against the candidate profile with a deterministic,
   keyless scorer.
4. **Draft** optional application notes for shortlisted roles.
5. **Publish** an HTML digest, CSV tracker, and run summary.
6. **Email** the digest only when explicitly requested.

The default matcher is deterministic and requires no AI API key. An optional
LLM scorer and drafting stage are available for users who configure a provider.

## Quick start

### 1. Set up the project

From the repository root in PowerShell:

```powershell
.\setup.ps1
```

The setup script creates `.venv`, installs dependencies, creates `.env` from
`.env.example`, and prompts for Gmail settings.

To set up manually:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

### 2. Build the candidate profile

The pipeline uses `profile.json` for matching. Generate it from the resume:

```powershell
.\.venv\Scripts\python.exe -m jobhunt profile --resume cv.md
```

The extractor runs locally. It accepts `.pdf`, `.txt`, and `.md` files.

### 3. Run a dry run

```powershell
.\.venv\Scripts\python.exe -m jobhunt run --mock
```

This uses bundled fixtures and does not contact job boards or send email.

### 4. Run the complete workflow

The recommended workflow uses Claude's project `/jobhunt` command.
Use it in Claude CLI:

```powershell
claude -p "/jobhunt"
```

Or open the project in the Claude app and enter:

```text
/jobhunt
```

The browser stage searches signed-in boards with ego(lite), writes a research
CSV, and then the pipeline merges it with configured ATS listings. Claude CLI
and Claude app both use the project instructions in `CLAUDE.md` and the
integration files under `.claude/`.

Useful `/jobhunt` arguments:

```text
/jobhunt --no-send       # build the digest without emailing
/jobhunt --mock          # run offline fixtures
/jobhunt --limit 10      # cap the number of matched listings
```

## Direct PowerShell workflow

The wrapper script runs the ATS + browser pipeline and sends by default:

```powershell
.\jobhunt-all.ps1
```

Preview without email:

```powershell
.\jobhunt-all.ps1 -NoSend
```

Other wrapper options:

```powershell
.\jobhunt-all.ps1 -Mock
.\jobhunt-all.ps1 -Limit 10
.\jobhunt-all.ps1 -Scorer keyword
.\jobhunt-all.ps1 -NoAts
.\jobhunt-all.ps1 -BrowserCsv "results\<run-id>\AI-Job-Hunt.csv"
```

For direct control, call the Python module:

```powershell
.\.venv\Scripts\python.exe -m jobhunt run --browser-latest --send
.\.venv\Scripts\python.exe -m jobhunt run --browser-latest --no-draft
.\.venv\Scripts\python.exe -m jobhunt run --mock
```

`--send` is opt-in. Without it, the digest is still written to disk.

## Browser search plan

Generate a compact Markdown plan for browser research:

```powershell
.\.venv\Scripts\python.exe -m jobhunt boards --out search-links.md
```

In Git Bash, use forward slashes:

```bash
./.venv/Scripts/python.exe -m jobhunt boards --out search-links.md
```

The plan covers these configured boards:

- LinkedIn
- Naukri
- Foundit
- Shine
- Instahyre
- Indeed
- Cutshort
- Wellfound
- Hirist
- Glassdoor

Browser boards require an existing signed-in ego(lite) session. Login walls,
verification checks, and CAPTCHAs are skipped.

## Search sources

The pipeline can combine results from:

- **Browser boards:** LinkedIn, Naukri, Foundit, Shine, Instahyre, Indeed,
  Cutshort, Wellfound, Hirist, and Glassdoor
- **ATS providers:** Greenhouse, Lever, Ashby, and SmartRecruiters

ATS company slugs and providers are configured in `companies.yaml`.

## Configuration

| File | Purpose |
|---|---|
| `profile.json` | Candidate profile used by the matcher |
| `profile.example.json` | Offline sample profile |
| `cv.md` | Source of truth for candidate claims |
| `preferences.md` | Target roles, locations, seniority, and board rules |
| `config.yaml` | Filters, thresholds, limits, scoring, and output paths |
| `companies.yaml` | ATS company slugs and provider types |
| `.env` | Gmail SMTP credentials; never commit this file |
| `.env.example` | Template for Gmail settings |

The main filtering settings live under `filters` in `config.yaml`. Keep
`preferences.md`, `cv.md`, `profile.json`, and `config.yaml` aligned when
changing the target role or location.

### Gmail settings

Use a Google App Password, not the account password:

```text
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your-address@gmail.com
SMTP_PASS=your-google-app-password
MAIL_TO=your-address@gmail.com
```

No AI API key is needed for the default deterministic scorer. If using an LLM
provider, configure the provider-specific environment variables documented by
the selected provider.

## CLI reference

Run from the project root:

| Command | Description |
|---|---|
| `python -m jobhunt profile --resume cv.md` | Build `profile.json` from a resume |
| `python -m jobhunt run --mock` | Offline pipeline with bundled fixtures |
| `python -m jobhunt run --browser-latest` | Merge the newest browser research CSV |
| `python -m jobhunt run --browser-csv PATH` | Merge one specific browser CSV |
| `python -m jobhunt run --no-ats` | Use browser CSVs only |
| `python -m jobhunt run --send` | Email the generated digest |
| `python -m jobhunt boards --out search-links.md` | Generate a browser search plan |
| `python -m jobhunt import PATH` | Import a browser research CSV into the tracker |
| `python -m jobhunt applied JOB_ID` | Mark a job as applied |
| `python -m jobhunt followup --days 7` | List quiet applications |
| `python -m jobhunt stats` | Show tracker summary and export CSV |
| `python -m jobhunt failure --note "..."` | Email a failure notice |

Use `python -m jobhunt --help` or `python -m jobhunt run --help` for current
argument details.

## Outputs

| Path | Contents |
|---|---|
| `out/digest.html` | Human-readable HTML digest |
| `out/tracker.csv` | Application tracker export |
| `results/<run-id>/` | Browser/ATS research CSV and run summary |
| `drafts/<run-id>/` | Optional application drafts |
| `search-links.md` | Generated browser search plan |
| `seen.json` | Applied-job tracker and dedupe state |

The pipeline searches fresh on every run. `seen.json` is used for applied-job
tracking, not to hide jobs that were previously emailed.

## Troubleshooting

### `python` is not recognized

Install Python 3.10 or newer and enable the Python launcher, or run the setup
script with a Python executable already available on `PATH`.

### The browser command fails in Git Bash

Use the Git Bash-compatible path:

```bash
./.venv/Scripts/python.exe
```

Do not use a PowerShell path such as `.\.venv\Scripts\python.exe` inside Bash.

### No browser results are merged

Ensure a file named `AI-Job-Hunt.csv` exists under `results/<run-id>/`, then
run with `--browser-latest` or pass the CSV explicitly with `--browser-csv`.

### Email is not sent

The pipeline only sends when `--send` is present (or the wrapper is run
without `-NoSend`). Confirm `.env` contains a valid Gmail App Password and
`MAIL_TO`.

### A board asks for login or verification

Stop that board and continue. The agent does not enter credentials or solve
CAPTCHAs.

## Safety and privacy

- `.env` is gitignored and contains SMTP credentials.
- Never commit `.env`, app passwords, or personal account tokens.
- The pipeline does not apply to jobs or submit application forms.
- Browser research respects login walls and skips verification checks.
- Mock runs use bundled fixtures and do not write to the applied-job tracker.
