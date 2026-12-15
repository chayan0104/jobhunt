# Run plan — covering 100 target companies in four broad runs

`targets.md` has 100 companies, more than one browser sweep can cover well.
Run it in sections. Each section is one company-career-page sweep (Space H,
≤ ~25% of the listing budget) combined with the usual all-boards sweep
(Spaces A–G) in the same run, so every run stays broad.

| Run | Section | Focus |
|---|---|---|
| 1 | Priority 1: BFSI / FinTech (21) | Strongest domain match |
| 2 | Priority 2: Banks and financial GCCs (18) | Large employers with DevOps teams |
| 3 | Priority 3: Cloud / SaaS / Product (29) | Platform engineering, SRE |
| 4 | Priority 4: IT services / consulting (32) | High volume of openings |

## Before each run

1. Sign in to LinkedIn, Naukri, Foundit, Shine and Instahyre inside ego(lite).
   (Optional boards Cutshort/Wellfound/Hirist/Glassdoor: enable in
   `config.yaml` `boards:` only when signed in.)
2. Regenerate the plan for the section (optional; URLs don't change):

   ```powershell
   .\.venv\Scripts\python.exe -m jobhunt boards --section 1 --out search-links.md
   .\.venv\Scripts\python.exe -m jobhunt targets --section 1
   ```

3. In Claude Code, invoke `/jobhunt-research` — it follows the plan in
   `search-links.md` (one Space per source, ≥1 search per title family per
   board), then the section's company pages from `targets.md`.

## Merge and digest

```powershell
# ATS boards + the newest browser sweep, one ranked list + one email:
.\.venv\Scripts\python.exe -m jobhunt run --browser-latest --send

# or a specific sweep / boards only:
.\.venv\Scripts\python.exe -m jobhunt run --browser-csv results\<run-id>\AI-Job-Hunt.csv --send
.\.venv\Scripts\python.exe -m jobhunt run --no-ats --browser-latest --send
```

Cross-source duplicates (same role on Greenhouse and LinkedIn) merge into one
record keeping both links. Undated postings and remote roles with unstated
hiring country land in **Needs review**, not the digest — open them first.

## After each run

1. Open `results/<run-id>/summary.md` — per-source table shows what was
   searched, skipped, or blocked (e.g. Indeed CAPTCHA).
2. Verify each shortlisted listing is still open; edit drafts in
   `drafts/<run-id>/` before applying manually.
3. Every job in the mail digest gets the full card (score + rubric breakdown,
   why it fits, gaps, bullets, cover/outreach, verify-first questions).
