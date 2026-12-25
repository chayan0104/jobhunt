# Committed Cleanup

Removed extraneous files from the job-agent project:

- `src/` directory - Next.js application code mixed into the job-agent directory
- `.next/` directory - Next.js build artifacts

These files were not part of the core job-agent Python job-search pipeline.

The project is now clean with only the job-agent relevant files:
- jobagent/ Python package
- config.yaml, companies.yaml, preferences.md, cv.md, profile.json
- search_links.md, .gitignore, .claude/ configuration
- tests/ pytest suite