"""Build the daily HTML digest. Inline CSS only — Gmail strips <style> blocks."""
from __future__ import annotations

import html
from datetime import datetime
from pathlib import Path

from .fetch import Job
from .llm import format_breakdown
from .report import COLUMNS as CSV_COLUMNS

BG = "#0f1115"
CARD = "#171a21"
LINE = "#262b36"
TEXT = "#e6e8ec"
MUTED = "#8b93a3"
ACCENT = "#7c9cff"


def _badge(score: float | None) -> str:
    s = score or 0
    color = "#3fb950" if s >= 8.5 else "#d29922" if s >= 7 else "#8b949e"
    return (f'<span style="background:{color};color:#0f1115;font-weight:700;'
            f'padding:3px 9px;border-radius:999px;font-size:13px;">{s:.1f}</span>')


def _bullets(items: list[str]) -> str:
    if not items:
        return ""
    lis = "".join(
        f'<li style="margin:0 0 6px 0;color:{TEXT};font-size:14px;line-height:1.5;">'
        f'{html.escape(str(i))}</li>' for i in items)
    return f'<ul style="margin:8px 0 0 0;padding-left:18px;">{lis}</ul>'


def _section(label: str, body: str) -> str:
    if not body:
        return ""
    return (f'<div style="margin-top:14px;">'
            f'<div style="color:{MUTED};font-size:11px;letter-spacing:.09em;'
            f'text-transform:uppercase;font-weight:700;">{label}</div>{body}</div>')


def _note_box(label: str, text: str) -> str:
    return (f'<div style="margin-top:8px;padding:12px;background:#0d1017;'
            f'border:1px solid {LINE};border-radius:8px;color:{TEXT};font-size:14px;'
            f'line-height:1.6;white-space:pre-wrap;">{html.escape(text)}</div>')


def _as_items(value) -> list[str]:
    """Draft gaps are lists; screen-stage gaps/questions are one string."""
    if not value:
        return []
    if isinstance(value, (list, tuple)):
        return [str(v) for v in value if str(v).strip()]
    return [p.strip() for p in str(value).split(";") if p.strip()]


def _card(j: Job) -> str:
    """Full card for EVERY job in the mail — same layout, no blank sections.

    When the drafting stage was skipped or failed, the card falls back to the
    screen-stage evidence (reason / gaps / questions / rubric breakdown) and
    says so explicitly, instead of silently omitting the section. A card with
    empty sections looks broken and hides why a role ranked where it did.
    """
    d = j.draft or {}
    source = (j.sources[0] if j.sources else j.ats)
    meta = " · ".join(x for x in [j.company, j.location or "—", source,
                                  (j.posted_at or "")[:10] or None] if x)

    para = lambda t: (f'<p style="margin:8px 0 0 0;color:{TEXT};font-size:14px;'
                      f'line-height:1.6;">{html.escape(t)}</p>') if t else ""

    breakdown = format_breakdown(j.score_breakdown or {})
    breakdown_html = (
        f'<div style="color:{MUTED};font-size:12px;margin-top:6px;">'
        f'Score breakdown: {html.escape(breakdown)}</div>') if breakdown else ""

    fit = d.get("fit_summary") or j.reason or ""
    fit_html = para(fit) or para(
        "No fit summary was generated for this role — open the listing and "
        "check the requirements against your CV before applying.")

    gaps = _as_items(d.get("gaps")) or _as_items(j.gaps)
    questions = _as_items(d.get("questions_to_ask")) or _as_items(j.questions)

    cover = d.get("cover_note")
    cover_html = _section("Cover note (edit before sending)", _note_box("cover", cover)) if cover \
        else _section("Cover note",
                      para("Draft not generated for this role (drafting stage "
                           "skipped or failed) — write it from the JD after opening the listing."))
    outreach = d.get("outreach_note")
    outreach_html = _section("Outreach note (draft)", _note_box("outreach", outreach)) if outreach \
        else _section("Outreach note",
                      para("No outreach draft for this role — use the cover note instead."))

    sources_note = ""
    if len(j.source_urls or []) > 1:
        sources_note = (f'<span style="color:{MUTED};font-size:11px;">'
                        f'seen on {html.escape(", ".join(dict.fromkeys(j.sources or [])))}</span>')

    return f"""
<div style="background:{CARD};border:1px solid {LINE};border-radius:12px;padding:18px;margin-bottom:14px;">
  <div style="display:flex;justify-content:space-between;align-items:flex-start;">
    <div style="font-size:17px;font-weight:700;color:{TEXT};">{html.escape(j.title)}</div>
    <div style="padding-left:12px;">{_badge(j.score)}</div>
  </div>
  <div style="color:{MUTED};font-size:13px;margin-top:5px;">{html.escape(meta)}</div>
  {breakdown_html}
  {para(j.reason or "")}
  {_section("Why it fits", fit_html)}
  {_section("Resume bullets for this role", _bullets(d.get("tailored_bullets", [])))}
  {_section("Honest gaps", _bullets(gaps))}
  {cover_html}
  {outreach_html}
  {_section("Ask them / verify first", _bullets(questions))}
  <div style="margin-top:16px;">
    <a href="{html.escape(j.apply_url or j.official_url or j.url)}" style="display:inline-block;background:{ACCENT};
       color:#0f1115;font-weight:700;font-size:14px;text-decoration:none;
       padding:10px 18px;border-radius:8px;">Apply directly →</a>
    <span style="color:{MUTED};font-size:11px;margin-left:10px;">{html.escape(j.job_id)}</span>
    {sources_note}
  </div>
</div>"""


def _apply_url(j: Job) -> str:
    """Direct-apply target: the ATS apply page when known, else the official
    listing URL, else wherever the role was found."""
    return j.apply_url or j.official_url or j.url or ""


def _remote_label(j: Job) -> str:
    """Same derivation as the results CSV (report.py)."""
    if j.remote_eligibility:
        return j.remote_eligibility
    return ("Remote (verify India eligibility)"
            if "remote" in (j.location or "").lower() else "Not stated")


def _csv_row(j: Job) -> list[str]:
    """One results-CSV row, values only (the link lives in _apply_url)."""
    return [j.title or "", j.company or "", j.employment_type or "Not stated",
            j.location or "Not stated", _remote_label(j), _apply_url(j)]


def _results_table(rows: list[Job]) -> str:
    """Every candidate in the mail body, mirroring the attached
    AI-Job-Hunt.csv exactly (same columns, same order) — with the Official
    URL rendered as a direct Apply link so roles can be opened from the
    inbox without unzipping the attachment."""
    if not rows:
        return ""
    head = "".join(
        f'<th style="text-align:left;padding:8px;color:{TEXT};font-size:11px;'
        f'letter-spacing:.05em;text-transform:uppercase;border-bottom:1px solid {LINE};">'
        f'{html.escape(col)}</th>' for col in CSV_COLUMNS)
    body_rows = []
    for i, j in enumerate(rows):
        vals = _csv_row(j)
        cells = []
        for idx, val in enumerate(vals):
            if idx == len(vals) - 1:  # Official URL -> direct Apply link
                cells.append(
                    f'<td style="padding:8px;font-size:12px;border-bottom:1px solid {LINE};">'
                    + (f'<a href="{html.escape(val)}" style="color:{ACCENT};font-weight:700;'
                       f'text-decoration:none;">Apply&nbsp;→</a>' if val
                       else f'<span style="color:{MUTED};">—</span>')
                    + "</td>")
            else:
                color = TEXT if idx < 2 else MUTED
                weight = "700" if idx == 0 else "400"
                cells.append(
                    f'<td style="padding:8px;color:{color};font-size:12px;font-weight:{weight};'
                    f'border-bottom:1px solid {LINE};">{html.escape(val)}</td>')
        bg = CARD if i % 2 == 0 else "#12151c"
        body_rows.append(f'<tr style="background:{bg};">{"".join(cells)}</tr>')
    return f"""
<div style="margin-top:22px;">
  <div style="color:{TEXT};font-size:16px;font-weight:800;">
    All {len(rows)} results ({html.escape(", ".join(CSV_COLUMNS))})
  </div>
  <div style="color:{MUTED};font-size:12px;margin:4px 0 10px 0;">
    Same rows and order as the attached AI-Job-Hunt.csv — tap Apply to open
    each listing directly from this mail.
  </div>
  <table role="presentation" cellpadding="0" cellspacing="0" width="100%"
         style="border-collapse:collapse;background:{CARD};border:1px solid {LINE};
                border-radius:12px;overflow:hidden;">
    <tr style="background:#12151c;">{head}</tr>
    {"".join(body_rows)}
  </table>
</div>"""


def build(jobs: list[Job], scanned: int, candidates: int, stats: dict,
          all_jobs: list[Job] | None = None) -> tuple[str, str]:
    """HTML digest: shortlist cards (apply button + drafts) on top, then the
    full results table for every candidate. `all_jobs` is every candidate in
    CSV (ranked) order; defaults to `jobs` for legacy callers."""
    today = datetime.now().strftime("%d %b %Y")
    subject = (f"{len(jobs)} job{'s' if len(jobs) != 1 else ''} worth your time — {today}"
               if jobs else f"No new matches today — {today}")

    if jobs:
        body = "".join(_card(j) for j in jobs)
    else:
        body = (f'<div style="background:{CARD};border:1px solid {LINE};border-radius:12px;'
                f'padding:24px;color:{MUTED};font-size:14px;">Scanned {scanned} postings, '
                f'nothing cleared the bar today. Boards are quiet on weekends.</div>')

    table_html = _results_table(list(all_jobs) if all_jobs is not None else list(jobs))

    html_doc = f"""<!doctype html><html><body style="margin:0;padding:20px;background:{BG};
font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;">
<div style="max-width:900px;margin:0 auto;">
  <div style="color:{TEXT};font-size:22px;font-weight:800;">Your job digest</div>
  <div style="color:{MUTED};font-size:13px;margin:6px 0 20px 0;">
    {today} · scanned {scanned} postings · {candidates} passed filters ·
    {len(jobs)} made the cut<br>
    tracker: {stats.get('tracked', 0)} seen · {stats.get('applied', 0)} applied
  </div>
  {body}
  {table_html}
  <div style="color:{MUTED};font-size:11px;line-height:1.6;margin-top:18px;
       border-top:1px solid {LINE};padding-top:14px;">
    Drafts are starting points, not send-ready. Read the JD, edit the note,
    then submit it yourself.
  </div>
</div></body></html>"""
    return subject, html_doc


def build_text(jobs: list[Job], scanned: int, candidates: int, stats: dict,
               all_jobs: list[Job] | None = None) -> str:
    """Plain-text alternative (the mailer's text part): counts, the shortlist
    with direct apply links, then every candidate as a tab-separated row in
    the results-CSV columns so the mail alone is enough to apply from."""
    today = datetime.now().strftime("%d %b %Y")
    lines = [
        "Your job digest",
        f"{today} - scanned {scanned} postings - {candidates} passed filters "
        f"- {len(jobs)} made the cut",
        f"tracker: {stats.get('tracked', 0)} seen - {stats.get('applied', 0)} applied",
        "",
    ]
    if jobs:
        lines += ["Shortlist (apply directly):"]
        for j in jobs:
            lines.append(
                f"- {j.title} - {j.company} "
                f"({'n/a' if j.score is None else f'{j.score:.1f}'}/10) "
                f"-> {_apply_url(j)}")
        lines.append("")
    else:
        lines += ["Scanned, nothing cleared the bar today.", ""]

    rows = list(all_jobs) if all_jobs is not None else list(jobs)
    if rows:
        lines.append(f"All {len(rows)} results (same rows as attached AI-Job-Hunt.csv):")
        lines.append("\t".join(CSV_COLUMNS))
        for j in rows:
            vals = _csv_row(j)
            lines.append("\t".join(v.replace("\t", " ").replace("\n", " ") for v in vals))
        lines.append("")
    lines.append("Drafts are starting points, not send-ready. Read the JD, "
                 "edit the note, then submit it yourself.")
    return "\n".join(lines) + "\n"


def write(html_doc: str, path: str | Path = "out/digest.html") -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html_doc, encoding="utf-8")
    return path
