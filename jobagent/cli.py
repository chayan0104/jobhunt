"""jobagent command line: `python -m jobagent <command>`.

Claude Code drives these commands through the /jobagent and /delete_earlier_jobs slash commands.
Nothing here applies, submits forms, uploads files, messages employers or solves CAPTCHAs.
Email is only sent when you pass --send explicitly. Mock runs never write seen.json.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Optional

from jobagent import __version__
from jobagent.boards import generate_search_links
from jobagent.browser_source import latest_browser_csv, read_browser_csv
from jobagent.cleanup import delete_runs, dir_size, find_stale_runs
from jobagent.config import ConfigError, Settings, load_json, load_settings, new_run_id, today_utc
from jobagent.dedupe import dedupe
from jobagent.digest import build_digest_html, build_digest_text
from jobagent.fetch import Job, fetch_all, load_companies
from jobagent.llm import ScreenResult, deterministic_kit, llm_kit, screen_with_llm
from jobagent.mailer import MailError, build_failure_notice, send_email
from jobagent.matcher import score_job
from jobagent.mock import mock_jobs
from jobagent.prefilter import apply_prefilter
from jobagent.profile import build_profile, extract_text, merge_profile, write_profile
from jobagent.providers import LLMError, build_provider
from jobagent.report import build_summary, write_pipeline_csv, write_text
from jobagent.store import Store


def _out(msg: str = "") -> None:
    print(msg)


def load_profile(s: Settings) -> dict[str, Any]:
    data = load_json(s.profile_path, None)
    if data is None:
        _out("[warn] profile.json not found. Run: python -m jobagent profile --resume cv.md")
        return {}
    return data


def _find_browser_csv(value: str, s: Settings) -> Path:
    direct = Path(value)
    if direct.is_file():
        return direct
    candidate = s.results_dir / value / "AI-Job-Hunt.csv"
    if candidate.is_file():
        return candidate
    raise ConfigError(f"No AI-Job-Hunt.csv found for '{value}' (looked in {candidate}).")


def _browser_csv_for_run(args: argparse.Namespace, s: Settings) -> Optional[Path]:
    if args.browser_run:
        return _find_browser_csv(args.browser_run, s)
    if s.get("browser.auto_include_latest", False):
        return latest_browser_csv(s.results_dir)
    return None


def _run_id_for(args: argparse.Namespace, s: Settings, mock: bool, csv_path: Optional[Path]) -> str:
    if mock:
        return f"mock-{new_run_id()}"
    if args.run_id:
        return args.run_id
    if csv_path is not None and csv_path.parent.parent.resolve() == s.results_dir.resolve():
        return csv_path.parent.name
    return new_run_id()


def _row(
    job: Job,
    decision: str,
    score: Optional[float] = None,
    reasons: tuple[str, ...] | list[str] = (),
    gaps: tuple[str, ...] | list[str] = (),
    method: str = "",
    reject_reason: str = "",
) -> dict[str, Any]:
    return {
        "decision": decision,
        "score": "" if score is None else f"{score:.1f}",
        "title": job.title,
        "company": job.company,
        "location": job.location,
        "posted": job.posted.isoformat() if job.posted else "",
        "source": job.source,
        "needs_review": "yes" if job.needs_review else "",
        "url": job.url,
        "reasons": " | ".join(reasons),
        "gaps": " | ".join(gaps),
        "job_id": job.job_id,
        "reject_reason": reject_reason,
        "method": method,
    }


def _category(reason: str) -> str:
    return reason.split(":")[0].split(" (")[0].strip() or "other"


# --- commands ---------------------------------------------------------------
def cmd_run(args: argparse.Namespace, s: Settings) -> int:
    today = today_utc()
    mock = bool(args.mock)
    if mock and args.send:
        _out("Refusing --send with --mock: mock runs never email and never write seen.json.")
        return 2

    filters = s.section("filters")
    profile = load_profile(s)
    errors: list[str] = []
    browser: dict[str, Any] = {"file": "", "rows": 0, "skipped": 0}
    csv_path = None if mock or args.code_only else _browser_csv_for_run(args, s)
    if not mock and args.board_search and not args.code_only:
        from jobagent.browser_search import run_board_search

        search_run_id, csv_path = run_board_search(s, today)
        args.run_id = search_run_id
    run_id = _run_id_for(args, s, mock, csv_path)
    run_dir = s.results_dir / run_id
    drafts_dir = s.drafts_dir / run_id
    digest_path = s.mock_out_dir / "digest.html" if mock else s.digest_path

    # 1. fetch
    if mock:
        fetched = mock_jobs(today)
        _out(f"[fetch] mock fixtures loaded: {len(fetched)} listings (no network).")
    else:
        fetched = []
        if args.no_ats:
            _out("[fetch] ATS boards skipped (--no-ats).")
        else:
            companies = load_companies(s.companies_path)
            _out(f"[fetch] querying {len(companies)} company boards (Greenhouse, Lever, Ashby, SmartRecruiters)...")
            ats_jobs, ats_errors = fetch_all(
                companies,
                workers=int(s.get("max_workers", 12)),
                max_age_days=int(filters.get("max_age_days", 2)),
                today=today,
            )
            fetched.extend(ats_jobs)
            errors.extend(f"ATS error: {e}" for e in ats_errors)
            _out(f"[fetch] ATS listings: {len(ats_jobs)} ({len(ats_errors)} board errors)")
        if csv_path is not None:
            b_jobs, b_skipped = read_browser_csv(csv_path, today)
            fetched.extend(b_jobs)
            browser = {"file": str(csv_path), "rows": len(b_jobs), "skipped": len(b_skipped)}
            _out(f"[fetch] browser rows: {len(b_jobs)} (skipped {len(b_skipped)}, e.g. already applied)")
        else:
            _out("[fetch] no browser CSV for this run (pass --browser-run <run-id> to merge one).")

    n_fetched = len(fetched)
    # 2. dedupe + prefilter
    unique, dup_pairs = dedupe(fetched)
    kept, rejected = apply_prefilter(
        unique,
        filters,
        today,
        candidate_years=int(profile.get("years_experience") or 0) or None,
    )
    _out(f"[prefilter] {len(unique)} unique -> {len(kept)} kept, {len(rejected)} rejected")

    store = Store(None if mock else s.seen_path)
    applied_skipped: list[Job] = []
    seen_skipped: list[Job] = []
    fresh: list[Job] = []
    for job in kept:
        if store.is_applied_job(job):
            applied_skipped.append(job)
        elif not store.is_new(job, run_id):
            seen_skipped.append(job)
        else:
            fresh.append(job)

    # 3. screen (deterministic by default; LLM only with --scorer llm)
    weights = s.get("scoring.weights") or None
    matches = {j.job_id: score_job(j, profile, weights=weights, today=today) for j in fresh}
    scorer_name = "deterministic"
    warnings: list[str] = []
    provider = None
    screen: dict[str, ScreenResult] = {}
    if args.scorer == "llm":
        try:
            provider = build_provider(s.env, config=s.config)
        except LLMError as exc:
            warnings.append(f"LLM unusable ({exc}); used the deterministic scorer.")
        if provider is None and not warnings:
            warnings.append("No LLM configured (set LLM_PROVIDER and a key in .env); used the deterministic scorer.")
    if provider is not None:
        fallback_on = bool(s.get("screen_fallback", True))

        def _fallback(job: Job) -> ScreenResult:
            m = matches[job.job_id]
            return ScreenResult(m.score, m.reasons, m.gaps, "deterministic-fallback")

        screen, screen_warnings = screen_with_llm(
            fresh,
            profile,
            provider,
            batch_size=int(s.get("screen_batch_size", 12)),
            retries=int(s.get("screen_retries", 1)),
            jd_chars=int(s.get("screen_jd_chars", 1500)),
            fallback=_fallback if fallback_on else None,
        )
        warnings.extend(screen_warnings)
        scorer_name = provider.name
    else:
        screen = {jid: ScreenResult(m.score, m.reasons, m.gaps, "deterministic") for jid, m in matches.items()}
    _out(f"[screen] scored {len(screen)} new listings with {scorer_name}")

    # 4. decisions
    threshold = float(s.get("score_threshold", 6.0))
    cap = int(s.get("max_per_digest", 8))
    by_id = {j.job_id: j for j in fresh}
    decisions: dict[str, str] = {}
    rows: list[dict[str, Any]] = []
    shortlist: list[tuple[Job, dict[str, Any]]] = []
    for jid, sr in sorted(screen.items(), key=lambda kv: kv[1].score, reverse=True):
        job = by_id.get(jid)
        if job is None:
            continue
        if sr.score >= threshold and len(shortlist) < cap:
            decision = "shortlist"
        elif sr.score >= threshold:
            decision = "overflow"
        else:
            decision = "below_threshold"
        decisions[jid] = decision
        row = _row(job, decision, sr.score, sr.reasons, sr.gaps, sr.method)
        rows.append(row)
        if decision == "shortlist":
            shortlist.append((job, row))
    for job in fresh:
        if job.job_id not in decisions:
            rows.append(_row(job, "unscreened", reject_reason="no score (LLM fallback disabled)"))
    for job in applied_skipped:
        rows.append(_row(job, "already_applied", reject_reason="already applied"))
    for job in seen_skipped:
        rows.append(_row(job, "seen_before", reject_reason="seen in an earlier run"))
    for job, reason in rejected:
        rows.append(_row(job, "rejected", reject_reason=reason))
    for keep, drop, reason in dup_pairs:
        rows.append(_row(drop, "duplicate", reject_reason=f"duplicate of {keep.job_id} ({reason})"))

    # 5. draft application kits for the shortlist
    drafts_dir.mkdir(parents=True, exist_ok=True)
    jd_chars = int(s.get("draft_jd_chars", 6000))
    for job, _row_data in shortlist:
        match = matches[job.job_id]
        draft_provider = provider if bool(s.get("draft_with_llm", False)) else None
        kit = llm_kit(job, match, profile, draft_provider, jd_chars)
        write_text(drafts_dir / f"{job.job_id}.md", kit)
    _out(f"[draft] {len(shortlist)} application kit(s) -> {drafts_dir}")

    # 6. digest (+ optional email)
    shortlist_rows = [row for _, row in shortlist]
    stats: dict[str, Any] = {
        "fetched": n_fetched,
        "duplicates": len(dup_pairs),
        "prefilter_kept": len(kept),
        "prefilter_rejected": len(rejected),
        "already_applied": len(applied_skipped),
        "seen_before": len(seen_skipped),
        "screened": len(screen),
        "shortlisted": len(shortlist),
        "overflow": sum(1 for d in decisions.values() if d == "overflow"),
        "below_threshold": sum(1 for d in decisions.values() if d == "below_threshold"),
        "scorer": scorer_name,
        "reject_reasons": dict(Counter(_category(reason) for _, reason in rejected)),
    }
    notes = errors + warnings
    html_doc = build_digest_html(run_id, shortlist_rows, stats, mock=mock, notes=notes)
    write_text(digest_path, html_doc)
    write_text(run_dir / "digest.html", html_doc)

    email_status = "not requested (add --send to email the digest)"
    if args.send and not shortlist_rows:
        email_status = "NOT sent: no shortlisted roles"
    elif args.send:
        subject = f"[jobagent] {len(shortlist_rows)} shortlisted role(s) - run {run_id}"
        csv_data = (run_dir / "pipeline.csv").read_bytes()
        try:
            recipient = send_email(
                s.env,
                subject,
                html_doc,
                build_digest_text(run_id, shortlist_rows),
                attachments=[("AI-Job-Hunt.csv", csv_data)],
            )
            email_status = f"sent to {recipient}"
        except (MailError, ConfigError) as exc:
            email_status = f"NOT sent: {exc}"
    _out(f"[email] {email_status}")

    # 7. results + persistence
    summary = build_summary(
        run_id, stats, shortlist_rows, notes, browser, mock=mock, email_status=email_status
    )
    write_pipeline_csv(run_dir / "pipeline.csv", rows)
    write_text(run_dir / "summary.md", summary)
    if not mock:
        store.prune_rejected()
        persistence_decisions = {
            job.job_id: decisions.get(job.job_id, "unscreened")
            for job in fresh
        }
        persistence_decisions.update(
            {job.job_id: "already_applied" for job in applied_skipped}
        )
        persistence_decisions.update(
            {job.job_id: "seen_before" for job in seen_skipped}
        )
        persistence_decisions.update(
            {job.job_id: "rejected" for job, _reason in rejected}
        )
        persistence_decisions.update(
            {drop.job_id: "duplicate" for _keep, drop, _reason in dup_pairs}
        )
        for job in fetched:
            decision = persistence_decisions.get(job.job_id, "fetched")
            if decision == "rejected":
                continue
            store.record_seen(
                job,
                run_id,
                decision,
            )
        store.save()
        store.export_tracker(s.tracker_path)

    _out("")
    _out(f"Run {run_id} complete ({'MOCK' if mock else 'live'}, scorer={scorer_name}).")
    _out(f"Shortlisted {len(shortlist_rows)} of {len(fresh)} new listings (threshold {threshold}).")
    for job, row in shortlist:
        _out(f"  {row['score']}  {job.title} @ {job.company} | {job.location or 'n/a'} | {job.url}")
    _out(f"Digest:  {digest_path}")
    _out(f"Results: {run_dir}")
    _out(f"Drafts:  {drafts_dir}")
    if mock:
        _out("Mock run: seen.json was not read or written.")
    else:
        _out(f"Tracker dedupe index updated: {s.seen_path}")
    return 0


def cmd_newrun(args: argparse.Namespace, s: Settings) -> int:
    run_id = new_run_id()
    (s.results_dir / run_id).mkdir(parents=True, exist_ok=True)
    _out(run_id)
    return 0


def cmd_boards(args: argparse.Namespace, s: Settings) -> int:
    path, spaces = generate_search_links(s)
    for sp in spaces:
        minimum = sum(1 for r in sp.rows if r.minimum)
        _out(f"Space {sp.letter} - {sp.label}: {len(sp.rows)} searches ({minimum} per-source minimum)")
    _out(f"Wrote {path}")
    return 0


def cmd_profile(args: argparse.Namespace, s: Settings) -> int:
    resume = s.resolve(args.resume)
    if not resume.is_file():
        raise ConfigError(f"Resume not found: {resume}")
    text = extract_text(resume)
    prefs = s.preferences_path.read_text(encoding="utf-8") if s.preferences_path.is_file() else ""
    extracted = build_profile(text, prefs)
    existing = load_json(s.profile_path, {}) or {}
    if args.replace:
        merged = merge_profile(existing, extracted)
    else:  # hand-curated fields win; extraction only fills gaps
        merged = merge_profile(extracted, existing)
    merged["target_titles"] = list(dict.fromkeys(list(existing.get("target_titles") or []) + list(extracted.get("target_titles") or [])))
    write_profile(s.profile_path, merged)
    _out(f"Wrote {s.profile_path} (previous copy kept as .bak)")
    _out(
        f"name={merged.get('name')} | title={merged.get('current_title')} | "
        f"years={merged.get('years_experience')} | core_skills={len(merged.get('core_skills') or [])}"
    )
    return 0


def cmd_applied(args: argparse.Namespace, s: Settings) -> int:
    store = Store(s.seen_path)
    try:
        record = store.mark_applied(args.job_id, args.note or "")
    except KeyError as exc:
        _out(str(exc.args[0]))
        return 1
    store.save()
    store.export_tracker(s.tracker_path)
    _out(f"Marked applied: {record['title']} @ {record['company']} ({record['job_id']})")
    _out(f"Tracker updated: {s.tracker_path}")
    return 0


def cmd_followup(args: argparse.Namespace, s: Settings) -> int:
    from jobagent.config import today_utc as _today

    due = Store(s.seen_path).followups(args.days, _today())
    if not due:
        _out(f"No applications older than {args.days} day(s) without a follow-up.")
        return 0
    _out(f"Follow-up nudges ({len(due)}), applied {args.days}+ days ago:")
    for rec in due:
        _out(f"- {rec['job_id']}  {rec['title']} @ {rec['company']}  applied {rec['applied_at'][:10]}  {rec.get('url', '')}")
    _out("jobagent sends nothing. Check each portal yourself and follow up by hand if you choose.")
    return 0


def cmd_stats(args: argparse.Namespace, s: Settings) -> int:
    st = Store(s.seen_path).stats()
    _out(f"Seen jobs: {st['seen_jobs']}")
    _out(f"Applied (explicitly marked): {st['applied']}")
    _out(f"Last run: {st['last_run'] or 'never'}")
    for source, count in sorted(st["by_source"].items(), key=lambda kv: -kv[1]):
        _out(f"  {source}: {count}")
    return 0


def cmd_failure(args: argparse.Namespace, s: Settings) -> int:
    run_id = args.run_id or new_run_id()
    subject, html_doc, text = build_failure_notice(args.note, run_id)
    if not args.send:
        _out("Failure notice preview (NOT emailed; add --send to email it):")
        _out(subject)
        _out(text)
        return 0
    try:
        recipient = send_email(s.env, subject, html_doc, text)
    except (MailError, ConfigError) as exc:
        _out(f"NOT sent: {exc}")
        return 1
    _out(f"Failure notice sent to {recipient}.")
    return 0


def cmd_email(args: argparse.Namespace, s: Settings) -> int:
    run_dir = s.results_dir / args.run_id
    pipeline_path = run_dir / "pipeline.csv"
    digest_path = run_dir / "digest.html"
    if not pipeline_path.is_file() or not digest_path.is_file():
        _out(f"No saved digest found for run {args.run_id}.")
        return 1

    with pipeline_path.open("r", encoding="utf-8-sig", newline="") as fh:
        rows = [row for row in csv.DictReader(fh) if row.get("decision") == "shortlist"]
    if not rows:
        _out(f"NOT sent: run {args.run_id} has no shortlisted roles.")
        return 1

    store = Store(s.seen_path)
    if store.is_emailed(args.run_id):
        _out(f"Already sent: run {args.run_id} was emailed previously.")
        return 0
    if not args.send:
        _out(f"Email preview: {len(rows)} shortlisted role(s) from run {args.run_id}.")
        _out("Add --send to email the saved digest.")
        return 0

    html_doc = digest_path.read_text(encoding="utf-8")
    text_doc = build_digest_text(args.run_id, rows)
    subject = f"[jobagent] {len(rows)} shortlisted role(s) - run {args.run_id}"
    csv_data = pipeline_path.read_bytes()
    try:
        recipient = send_email(
            s.env,
            subject,
            html_doc,
            text_doc,
            attachments=[("AI-Job-Hunt.csv", csv_data)],
        )
    except (MailError, ConfigError) as exc:
        _out(f"NOT sent: {exc}")
        return 1

    digest_hash = hashlib.sha256(html_doc.encode("utf-8")).hexdigest()
    store.record_emailed(args.run_id, recipient, digest_hash)
    store.save()
    _out(f"Saved digest sent to {recipient}.")
    return 0


def cmd_cleanup(args: argparse.Namespace, s: Settings) -> int:
    days = None if args.all else (
        args.days if args.days is not None else int(s.get("cleanup.retention_days", 7))
    )
    stale = find_stale_runs(s.root, days, keep=[args.keep] if args.keep else [])
    if not stale:
        _out("Nothing to delete in results/ or drafts/." if days is None else f"Nothing older than {days} day(s) in results/ or drafts/.")
        return 0
    total = sum(dir_size(p) for p in stale)
    for p in stale:
        _out(f"  {p.parent.name}/{p.name}")
    if args.dry_run:
        scope = "all run folders" if days is None else f"folders older than {days} day(s)"
        _out(f"Dry run: {len(stale)} {scope}, {total / 1024:.1f} KB would be deleted. Nothing removed.")
        return 0
    removed = delete_runs(s.root, stale)
    _out(f"Deleted {removed} folder(s), freed {total / 1024:.1f} KB.")
    _out("Not touched: seen.json, out/tracker.csv, out/digest.html, .env, profile.json, cv.md, preferences.md, config files.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="jobagent",
        description="Keyless job-search pipeline driven by Claude Code. Never applies or submits.",
    )
    parser.add_argument("--version", action="version", version=f"jobagent {__version__}")
    sub = parser.add_subparsers(dest="command", metavar="<command>")

    r = sub.add_parser("run", help="fetch, prefilter, score, draft and build the digest")
    r.add_argument("--mock", action="store_true", help="offline fixtures; never writes seen.json")
    r.add_argument("--scorer", choices=["deterministic", "llm"], default="deterministic")
    r.add_argument("--send", action="store_true", help="email the digest (needs SMTP settings in .env)")
    r.add_argument("--browser-run", metavar="RUN_ID", help="merge results/<RUN_ID>/AI-Job-Hunt.csv")
    r.add_argument("--board-search", action="store_true", help="run code-only browser search across six boards")
    r.add_argument(
        "--code-only",
        action="store_true",
        help="use only keyless ATS adapters; skip browser research",
    )
    r.add_argument("--run-id", help="explicit run id (default: new timestamp)")
    r.add_argument("--no-ats", action="store_true", help="skip ATS boards; use the browser CSV only")

    sub.add_parser("newrun", help="create results/<run-id>/ and print the run id")

    pr = sub.add_parser("profile", help="build profile.json from a resume (cv.md or PDF)")
    pr.add_argument("--resume", required=True, help="path to cv.md or a PDF")
    pr.add_argument("--replace", action="store_true", help="extracted values override existing profile fields")

    sub.add_parser("boards", help="write search_links.md (ego(lite) search plan)")

    ap = sub.add_parser("applied", help="mark a job as applied (the only way it enters the tracker)")
    ap.add_argument("job_id")
    ap.add_argument("--note", default="")

    fu = sub.add_parser("followup", help="list applications with no reply after N days")
    fu.add_argument("--days", type=int, default=7)

    sub.add_parser("stats", help="tracker summary")

    fl = sub.add_parser("failure", help="draft (and with --send, email) a FAILED notice")
    fl.add_argument("--note", required=True)
    fl.add_argument("--run-id")
    fl.add_argument("--send", action="store_true")

    em = sub.add_parser("email", help="email a saved digest without rerunning the pipeline")
    em.add_argument("--run-id", required=True, help="run id whose saved digest should be emailed")
    em.add_argument("--send", action="store_true", help="send the saved digest")

    cl = sub.add_parser("cleanup", help="delete results/ and drafts/ folders older than N days")
    age = cl.add_mutually_exclusive_group()
    age.add_argument("--days", type=int, help="default: cleanup.retention_days in config.yaml (7)")
    age.add_argument("--all", action="store_true", help="delete every results/ and drafts/ run folder")
    cl.add_argument("--dry-run", action="store_true", help="list what would be deleted")
    cl.add_argument("--keep", help="never delete this run id")
    return parser


HANDLERS = {
    "run": cmd_run,
    "newrun": cmd_newrun,
    "profile": cmd_profile,
    "boards": cmd_boards,
    "applied": cmd_applied,
    "followup": cmd_followup,
    "stats": cmd_stats,
    "failure": cmd_failure,
    "email": cmd_email,
    "cleanup": cmd_cleanup,
}


def main(argv: Optional[list[str]] = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")  # Windows consoles: never crash on unicode
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        return 0
    try:
        settings = load_settings()
        return HANDLERS[args.command](args, settings)
    except ConfigError as exc:
        print(f"Config error: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130
