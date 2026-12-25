# Cleanup Summary

Removed extraneous files that were not part of the job-agent project:

- `src/` directory - Next.js application code (app/, db/ directories)
- `.next/` directory - Next.js build artifacts (cache, diagnostics, manifests, build chunks)

These files were from a separate Next.js application mixed into the job-agent directory but were not part of the core job-agent Python job-search pipeline.

The project is now clean with only the job-agent relevant files:
- `jobagent/` - Python package (cli, fetch, dedupe, prefilter, matcher, llm, providers, digest, report, store, profile, boards, browser_source, mailer, cleanup, mock, config)
- `config.yaml` - Project configuration
- `companies.yaml` - ATS board slugs
- `cv.md` - CV source of truth
- `preferences.md` - Job preferences and board rules
- `profile.json` - Candidate profile
- `search_links.md` - Generated search plan
- `.claude/` - Claude Code configuration
- `tests/` - pytest suite
- `.gitignore` - Properly excludes `.env`, `seen.json`, `results/`, `drafts/`, `out/`, and `.venv/`