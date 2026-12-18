---
description: Delete all previous job search records and generated outputs
allowed-tools: Bash(*)
---

Delete only job-run records and generated outputs:

!`rm -rf -- out results drafts logs C:/Users/mecha/ego/jobhunt-*; rm -f -- seen.json search-links.md; printf 'Deleted previous job records.\n'`

Do not delete `.env`, `profile.json`, configuration, CV, source code, or the
`C:/Users/mecha/ego` directory itself. Only generated `jobhunt-*` run folders
inside it are removed.
