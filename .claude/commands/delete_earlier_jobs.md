---
description: Delete all previous job search records and generated outputs
allowed-tools: Bash(*)
---

Delete only job-run records and generated outputs:

!`rm -rf -- out results drafts logs; rm -f -- seen.json search-links.md; printf 'Deleted previous job records.\n'`

Do not delete `.env`, `profile.json`, configuration, CV, or source code.
