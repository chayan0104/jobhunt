"""HTML digest builder. Inline CSS and table layout so it renders in Gmail."""

from __future__ import annotations

import html
from datetime import datetime
from typing import Any

CARD = "background:#ffffff;border:1px solid #e2e8f0;border-radius:8px;"
CELL = "padding:10px 12px;border-bottom:1px solid #e2e8f0;vertical-align:top;font-size:14px;color:#1e293b;"
MUTED = "color:#64748b;font-size:12px;"
BADGE = "display:inline-block;background:#fef3c7;color:#92400e;font-size:11px;padding:2px 6px;border-radius:4px;"


def _score_color(score: float) -> str:
    if score >= 8:
        return "#15803d"
    if score >= 7:
        return "#2563eb"
    return "#b45309"


def build_digest_html(
    run_id: str,
    shortlist: list[dict[str, Any]],
    stats: dict[str, Any],
    *,
    mock: bool = False,
    notes: list[str] | None = None,
) -> str:
    esc = html.escape
    generated = datetime.now().strftime("%Y-%m-%d %H:%M")
    banner = (
        f'<div style="{CARD}padding:10px 14px;margin-bottom:14px;background:#fef2f2;color:#991b1b;">'
        "MOCK RUN: offline fixtures. Nothing was fetched live and seen.json was not touched.</div>"
        if mock
        else ""
    )

    rows_html: list[str] = []
    for r in shortlist:
        flag = f' <span style="{BADGE}">Needs review</span>' if r.get("needs_review") else ""
        link = (
            f'<a href="{esc(r["url"], quote=True)}" style="color:#1d4ed8;">Open listing</a>'
            if r.get("url")
            else '<span style="color:#94a3b8;">No link</span>'
        )
        rows_html.append(
            "<tr>"
            f'<td style="{CELL}"><strong style="font-size:20px;color:{_score_color(float(r["score"]))};">'
            f'{float(r["score"]):.1f}</strong></td>'
            f'<td style="{CELL}"><strong>{esc(r["title"])}</strong><br/>{esc(r["company"])}<br/>'
            f'<span style="{MUTED}">{esc(r.get("location") or "location not stated")}</span></td>'
            f'<td style="{CELL}">{esc(r.get("posted") or "undated")}{flag}<br/>'
            f'<span style="{MUTED}">{esc(r.get("source", ""))}</span></td>'
            f'<td style="{CELL}">{esc(r.get("reasons", ""))}</td>'
            f'<td style="{CELL}">{esc(r.get("gaps", "") or "none noted")}</td>'
            f'<td style="{CELL}">{link}</td>'
            "</tr>"
        )
    table = (
        f'<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="{CARD}border-collapse:separate;">'
        '<thead><tr style="background:#f1f5f9;">'
        + "".join(
            f'<th align="left" style="padding:10px 12px;font-size:12px;color:#475569;">{h}</th>'
            for h in ("Score", "Role", "Posted / source", "Why it fits", "Gaps", "Link")
        )
        + "</tr></thead><tbody>"
        + ("".join(rows_html) if rows_html else f'<tr><td colspan="6" style="{CELL}">No shortlisted roles this run.</td></tr>')
        + "</tbody></table>"
    )

    funnel = " &middot; ".join(
        f"{esc(label)}: <strong>{esc(str(stats.get(key, 0)))}</strong>"
        for key, label in (
            ("fetched", "Fetched"),
            ("prefilter_kept", "Passed filters"),
            ("screened", "Scored"),
            ("shortlisted", "Shortlisted"),
        )
    )
    note_html = ""
    if notes:
        items = "".join(f"<li>{esc(n)}</li>" for n in notes)
        note_html = f'<div style="{CARD}padding:12px 14px;margin-top:14px;"><strong style="font-size:13px;">Notes</strong><ul style="{MUTED}margin:6px 0 0 16px;padding:0;">{items}</ul></div>'

    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>jobagent digest {esc(run_id)}</title></head>
<body style="margin:0;padding:20px;background:#f8fafc;font-family:Arial,Helvetica,sans-serif;color:#1e293b;">
<div style="max-width:960px;margin:0 auto;">
{banner}
<h1 style="font-size:22px;margin:0 0 4px 0;">Job digest</h1>
<div style="{MUTED}">Run <strong>{esc(run_id)}</strong> &middot; generated {esc(generated)}</div>
<div style="font-size:13px;margin:12px 0 16px 0;">{funnel}</div>
{table}
{note_html}
<p style="{MUTED}margin-top:18px;">jobagent only finds, filters, ranks and drafts. It never applies, submits forms,
uploads a CV, messages employers or solves CAPTCHAs. Open each link yourself and decide.</p>
</div>
</body></html>
"""


def build_digest_text(run_id: str, shortlist: list[dict[str, Any]]) -> str:
    lines = [f"jobagent digest - run {run_id}", f"Shortlisted: {len(shortlist)}", ""]
    for i, r in enumerate(shortlist, 1):
        lines.append(f"{i}. [{float(r['score']):.1f}] {r['title']} - {r['company']} ({r.get('location', '')})")
        lines.append(f"   Posted: {r.get('posted') or 'undated'} | Source: {r.get('source', '')}")
        lines.append(f"   Link: {r.get('url', '')}")
        if r.get("gaps"):
            lines.append(f"   Gaps: {r['gaps']}")
    lines.append("")
    lines.append("Nothing was applied to. Review each link yourself.")
    return "\n".join(lines) + "\n"
