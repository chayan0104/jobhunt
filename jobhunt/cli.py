"""jobhunt CLI: profile -> fetch -> prefilter -> screen -> draft -> digest -> mail.

The agent never submits an application. It finds, filters, ranks and drafts.
A human reads the digest, edits the note, and presses submit.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import yaml

from . import boards as boards_mod
from . import digest as digest_mod
from . import llm, mailer, report as report_mod
from .browser_source import find_latest_research_csv, parse_research_csv
from .dedupe import dedupe
from .fetch import fetch_all, hydrate
from .matcher import rank_jobs
from .mock import fetch_all_mock
from .prefilter import prefilter, review_reasons
from .providers import LLMError, resolve
from .store import Store

ROOT = Path(__file__).resolve().parent.parent


def _load_env(path: str = ".env") -> None:
    """Minimal .env reader so there is no python-dotenv dependency."""
    p = Path(path)
    if not p.exists():
        return
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            k, v = k.strip(), v.strip().strip('"').strip("'")
            # Fill from .env when unset OR set-but-empty (an empty shell var
            # otherwise shadows a perfectly good .env value forever).
            if not (os.environ.get(k) or "").strip():
                os.environ[k] = v


def _cfg(path: str | Path) -> dict:
    p = Path(path)
    if not p.exists():
        raise SystemExit(f"config not found: {p}  (run from the project root)")
    return yaml.safe_load(p.read_text(encoding="utf-8")) or {}


def _load_profile(cfg: dict, allow_sample: bool) -> dict | None:
    path = Path(cfg.get("profile_file", "profile.json"))
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))

    sample = ROOT / "profile.example.json"
    if allow_sample and sample.exists():
        print(f"  ! {path} missing — using {sample.name} for this dry run.")
        print("    Build the real one: python -m jobhunt profile --resume resume.pdf")
        return json.loads(sample.read_text(encoding="utf-8"))

    print(f"missing {path} — run `python -m jobhunt profile --resume <file>` first")
    return None


# ------------------------------------------------------------------ profile --
def cmd_profile(args) -> int:
    src = Path(args.resume)
    if not src.exists():
        print(f"resume not found: {src}")
        return 1
    is_pdf = src.suffix.lower() == ".pdf"

    try:
        provider, model = resolve("draft")
        print(f"reading {src.name} via {provider.name}/{model} ...")
        profile = llm.build_profile(
            resume_bytes=src.read_bytes() if is_pdf else None,
            resume_text=None if is_pdf else src.read_text(encoding="utf-8", errors="replace"),
            is_pdf=is_pdf, provider=provider, model=model,
        )
    except (LLMError, ValueError) as e:
        print(f"profile extraction failed: {e}")
        return 1

    Path(args.out).write_text(json.dumps(profile, indent=2, ensure_ascii=False),
                              encoding="utf-8")
    print(f"wrote {args.out}\n")
    print(json.dumps(profile, indent=2, ensure_ascii=False)[:900])
    return 0


# ---------------------------------------------------------------------- run --
def cmd_run(args) -> int:
    cfg = _cfg(args.config)
    profile = _load_profile(cfg, allow_sample=args.mock)
    if profile is None:
        return 1
    store = Store(cfg.get("seen_file", "seen.json"))
    filters = cfg.get("filters", {}) or {}

    # ---- 1. fetch: ATS boards + (optionally) browser-researched boards ----
    # Broad mode: `run --browser-latest` merges the newest ego(lite) sweep
    # (LinkedIn / Naukri / Foundit / Shine / Instahyre via
    # `python -m jobhunt boards` + the jobhunt-research skill) into the SAME
    # funnel, so ATS and board finds compete on one ranked list.
    print("\n[1/5] fetching boards")
    source_stats: dict[str, dict] = {}
    browser_paths = list(args.browser_csv or [])
    if getattr(args, "browser_latest", False):
        latest = find_latest_research_csv("results")
        if latest:
            browser_paths.append(str(latest))
            print(f"  browser: newest research sweep {latest}")
        else:
            print("  ! --browser-latest: no results/*/AI-Job-Hunt.csv yet — "
                  "run /jobhunt-research first (see `python -m jobhunt boards`)")
            if not args.mock:
                return 1  # Browser CSV required for --browser-latest deep run
    elif (cfg.get("browser") or {}).get("auto_include_latest"):
        latest = find_latest_research_csv("results")
        if latest:
            browser_paths.append(str(latest))

    jobs = []
    if args.mock:
        jobs = fetch_all_mock()
        source_stats["ATS (mock)"] = {"seen": len(jobs), "opened": len(jobs), "status": "mock"}
    elif not args.no_ats:
        companies = _cfg(cfg.get("companies_file", "companies.yaml")).get("companies") or []
        if not companies:
            print("companies.yaml has no entries")
            return 1
        # Two-phase fetch: Greenhouse/SmartRecruiters lists come back without
        # JD bodies (content=false); survivors are hydrated after prefilter
        # (see [2/5] below). A 900-job board costs kilobytes, not megabytes.
        ats_jobs = fetch_all(companies, greenhouse_content=False)
        source_stats["ATS (Greenhouse/Lever/Ashby)"] = {
            "seen": len(ats_jobs), "opened": len(ats_jobs), "status": "searched"}
        jobs.extend(ats_jobs)

    for path in browser_paths:
        try:
            found = parse_research_csv(path)
        except (OSError, ValueError) as e:
            print(f"  ! browser CSV {path} unreadable ({e}) — skipping that source")
            source_stats[f"Browser ({Path(path).parent.name})"] = {
                "seen": 0, "opened": 0, "status": f"unreadable: {e}"}
            continue
        label = found[0].sources[0] if found and found[0].sources else "Browser boards"
        source_stats[f"{label} ({Path(path).parent.name})"] = {
            "seen": len(found), "opened": len(found), "status": "searched (ego(lite))"}
        print(f"  browser:{Path(path).parent.name:<24} {len(found):>4} jobs")
        jobs.extend(found)

    scanned = len(jobs)
    if not scanned:
        print("no postings fetched — check companies.yaml slugs / browser CSVs")
        return 1

    # A role on Greenhouse and LinkedIn is one job (dedupe.py).
    jobs, dupes_removed = dedupe(jobs)
    if dupes_removed:
        print(f"  dedupe: merged {dupes_removed} cross-source duplicate(s) "
              f"({scanned} captured -> {len(jobs)} unique)")

    # ---- 2. prefilter + dedupe (deterministic, free, no LLM)
    print("\n[2/5] filtering")
    jobs = prefilter(jobs, filters)
    passed_filters = len(jobs)
    if not args.mock and jobs:
        # Phase 2 of the fetch: JD bodies for light-list survivors only, then
        # re-run the (free) gates with the JD visible — the GCP-only gate and
        # the India-remote description hint can only work on real text.
        hydrate(jobs)
        # Second dedupe pass with JD bodies visible: cross-source copies
        # (ATS light job + board slim row) whose descriptions only became
        # comparable after hydration can now merge on evidence.
        jobs, dupes2 = dedupe(jobs)
        dupes_removed += dupes2
        if dupes2:
            print(f"  dedupe after hydration: merged {dupes2} more duplicate(s)")
        jobs = prefilter(jobs, filters)
        if len(jobs) < passed_filters:
            print(f"  re-filter after JD hydration dropped {passed_filters - len(jobs)} "
                  "(GCP-only / location evidence now visible)")
        passed_filters = len(jobs)
    # NO seen-suppression: every run searches fresh and mails its matches.
    # The store now only remembers jobs the candidate explicitly marked
    # applied (via `applied`), and only those are skipped - being emailed a
    # job once never hides it from the next run. Applied matching is
    # cross-source (store.is_applied_job): the same opening found on a board
    # must not resurface after applying via its ATS listing, or vice versa.
    kept = [j for j in jobs if not store.is_applied_job(j)]
    if len(kept) < len(jobs):
        print(f"  skipped {len(jobs) - len(kept)} already-applied job(s)")
    jobs = kept
    print(f"  candidates this run: {len(jobs)} (fresh search, no seen filter)")
    candidates = len(jobs)
    cap = args.limit or int((cfg.get("limits") or {}).get("max_listings") or 0)
    if cap and len(jobs) > cap:
        # Spend the LLM budget on the best deterministic fits, not on
        # whichever board happens to come first in companies.yaml.
        jobs = rank_jobs(jobs, profile)
        print("  ranked by deterministic profile fit before the cap")
        jobs = jobs[:cap]
        print(f"  capped at {cap} listings (config limits.max_listings / --limit)")

    if not jobs:
        subject, doc = digest_mod.build([], scanned, 0, store.stats())
        text_doc = digest_mod.build_text([], scanned, 0, store.stats())
        path = digest_mod.write(doc, cfg.get("digest_file", "out/digest.html"))
        print(f"\nnothing new today. preview: {path}")
        if args.send:
            try:
                mailer.send(subject, doc, text_body=text_doc)
            except Exception as e:
                print(f"  ! email failed ({type(e).__name__}: {e}) — digest still on disk")
                return 1
        return 0

    # ---- 3. screen
    scorer = "keyword" if args.scorer == "keyword" else "llm"
    if scorer == "keyword":
        print(f"\n[3/5] screening {len(jobs)} jobs (keyword stub — DEV ONLY)")
        llm.keyword_screen(jobs, profile)
    else:
        try:
            provider, model = resolve("screen")
        except LLMError as e:
            print(f"\n{e}\nNo key? Run with --scorer keyword for an offline dry run.")
            return 1
        print(f"\n[3/5] screening {len(jobs)} jobs via {provider.name}/{model}")
        llm.screen(jobs, profile,
                   batch_size=int(cfg.get("screen_batch_size", 8)),
                   jd_chars=int(cfg.get("screen_jd_chars", 1400)),
                   retries=int(cfg.get("screen_retries", 1)),
                   fallback=bool(cfg.get("screen_fallback", True)),
                   provider=provider, model=model,
                   constraints={
                       "locations": filters.get("locations"),
                       "work_arrangement": ["Remote", "Hybrid"],
                       "remote_eligibility": "India",
                       "employment_type": "Permanent",
                       "salary_floor": "none (no floor - undisclosed salary is fine)",
                       "seniority": "mid-level individual contributor, 5+ years; "
                                    "Staff/Principal/Manager titles are a seniority mismatch",
                   })

    # If every batch failed, the digest would be empty and — worse — we would
    # record these jobs as seen and never show them again. Bail instead.
    if scorer == "llm" and not any(j.score is not None for j in jobs):
        print("\n! screening scored nothing: every batch failed.\n"
              "  Not recording these jobs, so the next run retries them.\n"
              "  Check the warnings above (bad key, rate limit, wrong model id).")
        return 1

    threshold = float(cfg.get("score_threshold", 7.0))
    top_n = int(cfg.get("max_per_digest", 5))
    # Shortlist = clears the bar AND no unresolved hard constraint. Undated
    # postings and remote roles with unstated hiring country stay in the
    # report as Needs review (with the reason attached) instead of being
    # silently drafted for.
    for j in jobs:
        reasons = review_reasons(j, filters)
        if reasons and not j.questions:
            j.questions = "; ".join(reasons)
    shortlist = sorted(
        [j for j in jobs if (j.score or 0) >= threshold and not j.questions],
        key=lambda j: (-(j.score or 0),
                       -((j.score_breakdown or {}).get("core_skills") or 0)),
    )[:top_n]
    print(f"  {len(shortlist)} scored >= {threshold} with no unresolved constraints")

    # ---- 4. draft
    print(f"\n[4/5] drafting kits for {len(shortlist)}")
    if not shortlist:
        print("  nothing cleared the threshold")
    elif scorer == "keyword" or args.no_draft:
        print("  skipped (keyword scorer / --no-draft)")
    else:
        try:
            provider, model = resolve("draft")
            print(f"  via {provider.name}/{model}")
            llm.draft(shortlist, profile,
                      jd_chars=int(cfg.get("draft_jd_chars", 6000)),
                      provider=provider, model=model)
        except LLMError as e:
            print(f"  ! drafting unavailable: {e}")

    # ---- 5. digest + browser-format report (results/<run-id>/, drafts/<run-id>/)
    print("\n[5/5] digest")
    # The mail body carries the full results table (same ranked rows as the
    # CSV) so every candidate can be opened/applied to straight from the
    # inbox; the CSV stays attached for spreadsheets.
    ranked = report_mod.ranked_jobs(jobs, {j.job_id for j in shortlist})
    subject, doc = digest_mod.build(shortlist, scanned, candidates, store.stats(),
                                    all_jobs=ranked)
    text_doc = digest_mod.build_text(shortlist, scanned, candidates, store.stats(),
                                      all_jobs=ranked)
    path = digest_mod.write(doc, cfg.get("digest_file", "out/digest.html"))
    print(f"  wrote {path}")
    run_dir, _summary, attachments = report_mod.write_report(
        jobs, {j.job_id for j in shortlist}, scanned, passed_filters, store.stats(),
        source_stats=source_stats, duplicates_removed=dupes_removed)
    print(f"  wrote {run_dir}/AI-Job-Hunt.csv + summary.md, drafts in drafts/{run_dir.name}/")

    sent = False
    if args.send:
        try:
            mailer.send(subject, doc, attachments=attachments, text_body=text_doc)
            sent = True
            (run_dir / ".emailed").write_text(str(run_dir.name), encoding="utf-8")
        except Exception as e:  # bad app password, blocked port, offline
            print(f"  ! email failed ({type(e).__name__}: {e}) — digest still on disk")
    else:
        print("  --send not passed, email skipped")

    if args.mock:
        # Fixtures must never enter the dedupe store: recording them (or a
        # browser CSV merged into a mock run) would hide real roles from the
        # next genuine run as "already seen".
        print("  mock run: seen store untouched")
    else:
        store.record(jobs, emailed=sent)
    csv_path = store.export_csv(cfg.get("tracker_csv", "out/tracker.csv"))

    print(f"\nfunnel: {scanned} scanned -> {passed_filters} passed filters "
          f"-> {candidates} candidates -> {len(shortlist)} in digest")
    print(f"subject: {subject}")
    print(f"tracker: {store.stats()}  ({csv_path})")
    return 0


# ------------------------------------------------------------------ import --
def cmd_import(args) -> int:
    """Add browser-researched listings (AI-Job-Hunt.csv) to the tracker."""
    cfg = _cfg(args.config)
    try:
        jobs = parse_research_csv(args.csv)
    except (OSError, ValueError) as e:
        print(f"import failed: {e}")
        return 1
    jobs, dupes = dedupe(jobs)
    store = Store(cfg.get("seen_file", "seen.json"))
    # Applied jobs never re-enter the tracker, even under a board job_id:
    # match across sources (URL / requisition / company+title+location).
    before_applied = len(jobs)
    jobs = [j for j in jobs if not store.is_applied_job(j)]
    n_applied = before_applied - len(jobs)
    new = store.unseen(jobs)
    store.record(new, emailed=False)
    csv_path = store.export_csv(cfg.get("tracker_csv", "out/tracker.csv"))
    print(f"read listings, {dupes} intra-file duplicate(s) merged, "
          f"{n_applied} already-applied skipped, "
          f"{len(new)} new, {len(jobs) - len(new)} already tracked")
    print(f"tracker: {store.stats()}  ({csv_path})")
    return 0


# ------------------------------------------------------- boards + targets --
def _targets(args) -> list:
    path = Path(args.targets)
    if not path.exists():
        print(f"targets file not found: {path}")
        return []
    return boards_mod.targets_for_section(
        boards_mod.parse_targets(path.read_text(encoding="utf-8")), args.section)


def cmd_boards(args) -> int:
    """Print (or write) the ego(lite) search plan: one Space per board."""
    cfg = _cfg(args.config)
    plan = boards_mod.build_search_plan(cfg, cities=args.cities)
    targets = _targets(args)
    if args.out:
        Path(args.out).write_text(boards_mod.plan_to_markdown(plan, targets),
                                  encoding="utf-8")
        print(f"wrote {args.out} ({len(plan.steps)} searches, {len(targets)} target companies)")
    else:
        for label, steps in plan.by_source().items():
            s0 = steps[0]
            print(f"Space {s0.space}  {label:<16} {len(steps):>3} searches")
            for s in steps[:2]:
                print(f"    {s.title_family:<14} {s.title}  -> {s.url}")
            if len(steps) > 2:
                print(f"    ... and {len(steps) - 2} more (use --out for every URL)")
    for skipped in plan.skipped:
        print(f"  skipped: {skipped}")
    print(f"\n{len(plan.steps)} searches across {len(plan.by_source())} sources; "
          f"{len(targets)} target companies"
          + (f" in section {args.section}" if args.section else ""))
    print("Run /jobhunt-research in Claude Code for the browser sweep, then:")
    print("  python -m jobhunt run --browser-latest   # ATS + boards, one ranked list")
    return 0


def cmd_targets(args) -> int:
    """List targets.md companies (run-plan sections 1-4)."""
    targets = _targets(args)
    if not targets:
        return 1
    current = None
    for t in targets:
        if t.priority != current:
            current = t.priority
            print(f"\nPriority {t.priority}: {t.section}")
        print(f"  {t.company:<38} {t.careers_url}")
    print(f"\ntotal: {len(targets)} companies"
          + (f" (section {args.section})" if args.section else ""))
    return 0


def cmd_followup(args) -> int:
    """List applied jobs quiet for >= --days, oldest first (your nudge list)."""
    store = Store(_cfg(args.config).get("seen_file", "seen.json"))
    due = store.followups(min_days=args.days)
    if not due:
        print(f"no follow-ups due ({args.days}+ days since application). "
              "Mark applications with: python -m jobhunt applied <job_id>")
        return 0
    print(f"{len(due)} application(s) quiet for {args.days}+ days — follow up:")
    for r in due:
        print(f"  {r['days_since']:>3}d  {r.get('company','?'):<28} {r.get('title','?')}")
        print(f"       applied {r.get('applied_on')}  {r.get('url','')}")
    return 0


# ------------------------------------------------------------------- misc --
def cmd_applied(args) -> int:
    store = Store(_cfg(args.config).get("seen_file", "seen.json"))
    ok = store.mark_applied(args.job_id)
    print("marked applied" if ok else f"unknown job_id: {args.job_id}")
    return 0 if ok else 1


def cmd_stats(args) -> int:
    cfg = _cfg(args.config)
    store = Store(cfg.get("seen_file", "seen.json"))
    print(json.dumps(store.stats(), indent=2))
    print(f"csv: {store.export_csv(cfg.get('tracker_csv', 'out/tracker.csv'))}")
    return 0


def cmd_failure(args) -> int:
    """Mail a FAILED notice (used by run.ps1 when the pipeline itself dies)."""
    try:
        mailer.send_failure(args.note, args.log)
    except Exception as e:
        print(f"  ! failure email failed ({type(e).__name__}: {e})")
        return 1
    return 0


def main(argv=None) -> int:
    _load_env()
    p = argparse.ArgumentParser(
        prog="jobhunt",
        description="Personal job-search agent. Finds and drafts; never submits.")
    p.add_argument("--config", default="config.yaml")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("profile", help="turn a resume into profile.json")
    sp.add_argument("--resume", required=True, help="path to a .pdf, .txt or .md resume")
    sp.add_argument("--out", default="profile.json")
    sp.set_defaults(func=cmd_profile)

    sr = sub.add_parser("run", help="run the daily pipeline")
    sr.add_argument("--mock", action="store_true", help="bundled fixtures, no network")
    sr.add_argument("--scorer", choices=["llm", "keyword", "claude"], default="llm",
                    help="keyword = offline stub, needs no API key ('claude' is an "
                         "alias for 'llm', kept for older docs)")
    sr.add_argument("--no-draft", action="store_true", help="skip the expensive stage")
    sr.add_argument("--send", action="store_true", help="actually email the digest")
    sr.add_argument("--limit", type=int, help="cap jobs sent to the LLM (cost guard)")
    sr.add_argument("--browser-csv", action="append", metavar="PATH",
                    help="merge an ego(lite) research CSV (repeatable): "
                         "LinkedIn/Naukri/Foundit/Shine/Instahyre finds join the ATS funnel")
    sr.add_argument("--browser-latest", action="store_true",
                    help="merge the newest results/*/AI-Job-Hunt.csv")
    sr.add_argument("--no-ats", action="store_true",
                    help="browser boards only (skip Greenhouse/Lever/Ashby)")
    sr.set_defaults(func=cmd_run)

    si = sub.add_parser("import", help="add browser-researched listings to the tracker")
    si.add_argument("csv", help="path to results/<run-id>/AI-Job-Hunt.csv")
    si.set_defaults(func=cmd_import)

    sb = sub.add_parser("boards", help="ego(lite) search plan for all signed-in boards")
    sb.add_argument("--section", type=int, choices=[1, 2, 3, 4],
                    help="only this targets.md priority section (run plan)")
    sb.add_argument("--targets", default="targets.md")
    sb.add_argument("--cities", action="store_true",
                    help="add per-city LinkedIn/Indeed searches (search-links matrix)")
    sb.add_argument("--out", help="write the full plan (every URL + targets) to this .md file")
    sb.set_defaults(func=cmd_boards)

    st = sub.add_parser("targets", help="list target companies from targets.md")
    st.add_argument("--section", type=int, choices=[1, 2, 3, 4])
    st.add_argument("--targets", default="targets.md")
    st.set_defaults(func=cmd_targets)

    sa = sub.add_parser("applied", help="mark a job_id as applied")
    sa.add_argument("job_id")
    sa.set_defaults(func=cmd_applied)

    sfu = sub.add_parser("followup", help="list applied jobs quiet for >= N days (nudge list)")
    sfu.add_argument("--days", type=int, default=7)
    sfu.set_defaults(func=cmd_followup)

    ss = sub.add_parser("stats", help="tracker summary + CSV export")
    ss.set_defaults(func=cmd_stats)

    sf = sub.add_parser("failure", help="email a FAILED notice with an optional log")
    sf.add_argument("--note", default="The daily job-hunt run failed.")
    sf.add_argument("--log", help="path to the run log to attach")
    sf.set_defaults(func=cmd_failure)

    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
