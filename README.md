# Job Hunt

A one-command, keyless job-search agent.

`/jobhunt` searches the configured browser boards and ATS boards, matches jobs
against your profile, builds one digest, and emails it.

It never applies, submits forms, sends messages, uploads your CV, or solves
CAPTCHAs.

## Run

From the project root:

```powershell
claude -p "/jobhunt"
```

Or open Claude and type:

```text
/jobhunt
```

Useful options:

```powershell
claude -p "/jobhunt --no-send"   # keep digest on disk
claude -p "/jobhunt --mock"      # offline test
claude -p "/jobhunt --limit 10"  # cap matched jobs
```

Direct entry points:

```powershell
./jobhunt-all
.\jobhunt-all.ps1
```

## Sources

Browser boards:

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

ATS boards:

- Greenhouse
- Lever
- Ashby
- SmartRecruiters

Browser boards require a signed-in ego(lite) session. Login walls and CAPTCHAs
are skipped.

## Setup

Windows:

```powershell
.\setup.ps1
```

Manual:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

No AI API key is required. `.env` only needs Gmail SMTP settings for email:

```text
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your-address@gmail.com
SMTP_PASS=your-google-app-password
MAIL_TO=your-address@gmail.com
```

## Configuration

| File | Purpose |
|---|---|
| `profile.json` | Candidate profile used for matching |
| `config.yaml` | Filters, board settings, thresholds, output paths |
| `companies.yaml` | Greenhouse/Lever/Ashby/SmartRecruiters companies |
| `cv.md` | Source of truth for candidate claims |
| `preferences.md` | Job and location preferences |
| `.env` | Gmail SMTP settings |

Create or refresh `profile.json` locally:

```powershell
.\.venv\Scripts\python.exe -m jobhunt profile --resume cv.md
```

## Outputs

- `out/digest.html` — digest preview
- `out/tracker.csv` — tracker
- `results/<run-id>/` — browser and ATS results

The default matcher is deterministic and keyless. Optional AI scoring remains
available with `--scorer llm`, but is not used by `/jobhunt`.
