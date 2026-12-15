# Archive

One-off artifacts kept for reference only — **nothing in the pipeline reads
these files.** They are the raw inputs/outputs of a single browser-research
session (2026-12-14, run id `2026-12-14-1531`) that produced
`results/2026-12-14-1531/AI-Job-Hunt.csv`:

| File | What it was |
|---|---|
| `linkedin_cards.json`, `linkedin_details.json`, `linkedin_details2.json` | Raw LinkedIn listing/detail captures from that sweep |
| `build_synthesis_1531.py` | Hardcoded script that assembled that run's CSV from the captures |
| `drafts_1531.py` | Hardcoded script that generated that run's application drafts |

They live here (instead of the project root) so a fresh clone isn't greeted
by mystery files. Delete freely — the pipeline regenerates everything it
needs under `results/`, `drafts/`, and `out/`.
