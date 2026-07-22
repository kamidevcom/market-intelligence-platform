"""Self-contained HTML dashboard: full system state on one page.

`mip dashboard` renders everything the platform knows into reports/dashboard.html:
the explainable narrative, charts for every stored series, data freshness and
quality, and a system overview. Static HTML + Chart.js (CDN) - deliberately not
a web framework, which remains an open decision for Phase 7.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import date
from html import escape
from pathlib import Path
from typing import Any

import pandas as pd

from . import db, narrative
from .config import ASSET, SERIES

CHART_WINDOW_DAYS = 730  # ~2 years


# --------------------------------------------------------------------------
# Data collection
# --------------------------------------------------------------------------

def _chart_series(conn: sqlite3.Connection, series_id: str) -> pd.Series:
    frame = db.series_frame(conn, series_id)
    if frame.empty:
        return frame
    cutoff = frame.index.max() - pd.Timedelta(days=CHART_WINDOW_DAYS)
    return frame[frame.index >= cutoff]


def _to_points(frame: pd.Series) -> tuple[list[str], list[float | None]]:
    return ([ts.date().isoformat() for ts in frame.index],
            [round(float(v), 4) for v in frame.values])


def collect_context(conn: sqlite3.Connection, snapshot: dict[str, Any],
                    assessment: dict[str, Any], changes: list[str]) -> dict[str, Any]:
    today = date.today()

    # Charts ---------------------------------------------------------------
    charts: list[dict[str, Any]] = []

    close = _chart_series(conn, "wti.price.close")
    if not close.empty:
        labels, values = _to_points(close)
        ma20 = close.rolling(20).mean().round(2)
        ma50 = close.rolling(50).mean().round(2)
        charts.append({
            "id": "price", "title": "WTI Front-Month (CL=F) with 20/50-day MAs",
            "unit": "USD/bbl", "labels": labels,
            "datasets": [
                {"label": "Close", "data": values, "color": "#4fc3f7", "fill": True},
                {"label": "MA20", "data": [None if pd.isna(v) else float(v) for v in ma20.values], "color": "#ffb74d"},
                {"label": "MA50", "data": [None if pd.isna(v) else float(v) for v in ma50.values], "color": "#ba68c8"},
            ],
        })

    simple_charts = [
        ("wti.vol.ovx", "Implied Volatility (OVX)", "index", "#ef5350"),
        ("wti.inventory.us_commercial", "US Commercial Crude Inventories", "kbbl", "#66bb6a"),
        ("wti.inventory.cushing", "Cushing Crude Stocks (WTI delivery point)", "kbbl", "#4db6ac"),
        ("wti.inventory.spr", "Strategic Petroleum Reserve", "kbbl", "#a1887f"),
        ("wti.inventory.gasoline", "US Gasoline Stocks", "kbbl", "#f06292"),
        ("wti.inventory.distillate", "US Distillate Stocks", "kbbl", "#ce93d8"),
        ("wti.supply.us_production", "US Crude Production", "kbbl/d", "#ffd54f"),
        ("wti.supply.opec_production", "OPEC Crude Production (EIA STEO)", "Mbbl/d", "#ffab91"),
        ("wti.supply.refinery_util", "Refinery Utilization", "%", "#90caf9"),
        ("wti.trade.imports", "US Crude Imports", "kbbl/d", "#80cbc4"),
        ("wti.trade.exports", "US Crude Exports", "kbbl/d", "#bcaaa4"),
        ("wti.positioning.mm_net", "Managed Money Net Positioning", "contracts", "#26c6da"),
        ("wti.positioning.open_interest", "Open Interest (WTI futures)", "contracts", "#8d6e63"),
        ("macro.usd.broad", "Broad US Dollar Index", "index", "#9ccc65"),
        ("macro.rates.fedfunds", "Effective Fed Funds Rate", "%", "#ff8a65"),
        ("wti.price.spot", "WTI Spot, Cushing (cross-check)", "USD/bbl", "#7986cb"),
    ]
    for sid, title, unit, color in simple_charts:
        frame = _chart_series(conn, sid)
        if frame.empty:
            charts.append({"id": sid.replace(".", "_"), "title": title, "unit": unit,
                           "labels": [], "datasets": [], "empty": True})
            continue
        labels, values = _to_points(frame)
        charts.append({
            "id": sid.replace(".", "_"), "title": title, "unit": unit, "labels": labels,
            "datasets": [{"label": title, "data": values, "color": color, "fill": True}],
        })

    # Series status ----------------------------------------------------------
    status_rows = []
    for s in SERIES:
        last = db.last_ts(conn, s.series_id)
        count = conn.execute(
            "SELECT COUNT(*) AS c, SUM(is_revision) AS r FROM observations WHERE series_id=?",
            (s.series_id,),
        ).fetchone()
        if last is None:
            state, age = "missing", None
        else:
            age = (today - date.fromisoformat(last)).days
            state = "stale" if age > s.max_staleness_days else "ok"
        status_rows.append({
            "series_id": s.series_id, "description": s.description, "source": s.source,
            "frequency": s.frequency, "last": last or "-",
            "age": f"{age}d" if age is not None else "-",
            "state": state, "count": count["c"] or 0, "revisions": count["r"] or 0,
        })

    # System stats -------------------------------------------------------------
    totals = conn.execute(
        "SELECT (SELECT COUNT(*) FROM observations) AS obs, "
        "(SELECT COUNT(*) FROM raw_payloads) AS raw, "
        "(SELECT COUNT(*) FROM snapshots) AS snaps, "
        "(SELECT COUNT(*) FROM quality_issues) AS issues"
    ).fetchone()
    recent_issues = conn.execute(
        "SELECT created_at, COALESCE(series_id,'-') AS series_id, issue_type, detail "
        "FROM quality_issues ORDER BY id DESC LIMIT 12"
    ).fetchall()

    return {
        "asset": ASSET,
        "generated": db.utcnow_iso(),
        "snapshot": snapshot,
        "assessment": assessment,
        "changes": changes,
        "charts": charts,
        "status_rows": status_rows,
        "totals": dict(totals),
        "recent_issues": [dict(r) for r in recent_issues],
        "sources": sorted({s.source for s in SERIES}),
    }


# --------------------------------------------------------------------------
# Rendering
# --------------------------------------------------------------------------

BIAS_COLORS = {
    "bullish": "#2e7d32", "moderately bullish": "#558b2f",
    "neutral / mixed": "#616161",
    "moderately bearish": "#c62828", "bearish": "#b71c1c",
}

CAPABILITIES = [
    ("Connector-based ingestion",
     "Independent connectors for Yahoo Finance, EIA, FRED and CFTC COT (official API with "
     "validated mirror fallback). Providers are replaceable without touching the core (ADR-0008/0009)."),
    ("Revision-aware storage",
     "Append-only observations: provider revisions never overwrite history, so "
     "\"what did we know last week?\" stays answerable. Raw payloads archived for re-processing."),
    ("Data quality as visible data",
     "Freshness bounds per series, futures-vs-spot cross-check, jump detection. Failures "
     "surface in the narrative and this panel - never silent log lines."),
    ("Explainable market narrative",
     "Rule-based bias with supporting AND counteracting evidence; every claim traceable "
     "to a stored series and observation date. No black-box scores (ADR-0004)."),
    ("Qualitative confidence",
     "Low / Medium / High with explicit reasons that raise or lower it. Numeric scores "
     "deferred until a real model backs them (ADR-0006)."),
    ("Change detection",
     "Each narrative is built from a point-in-time snapshot and compared with the previous "
     "one to answer: what changed?"),
    ("Asset-agnostic core",
     "WTI is configuration, not code. The Series/Observation/Event model contains nothing "
     "oil-specific (ADR-0003)."),
]


def _li(items: list[str], cls: str) -> str:
    if not items:
        return "<p class='muted'>None.</p>"
    return "<ul class='" + cls + "'>" + "".join(f"<li>{escape(i)}</li>" for i in items) + "</ul>"


def render_html(ctx: dict[str, Any]) -> str:
    snap, assess = ctx["snapshot"], ctx["assessment"]
    bias = assess["bias"]
    bias_color = BIAS_COLORS.get(bias, "#616161")

    fact_cards = ""
    arrow = {"up": "&#9650;", "down": "&#9660;", "flat": "&#9644;"}
    for f in snap["facts"]:
        stale_badge = "<span class='badge stale'>STALE</span>" if f.get("stale") else ""
        pct = f" &middot; {f['percentile']:.0f}th pct" if f.get("percentile") is not None else ""
        fact_cards += f"""
        <div class='card fact'>
          <div class='fact-head'>
            <span class='fact-label'>{escape(f['label'])}</span>
            <span class='dir dir-{f['direction']}'>{arrow.get(f['direction'], '')}</span>
          </div>
          <div class='fact-detail'>{escape(f['detail'])}{pct}</div>
          <div class='fact-meta'>series: {escape(f['series_id'])} &middot; as of {escape(str(f['as_of']))} {stale_badge}</div>
        </div>"""

    status_rows = ""
    for r in ctx["status_rows"]:
        status_rows += (f"<tr><td class='mono'>{escape(r['series_id'])}</td>"
                        f"<td>{escape(r['description'])}</td>"
                        f"<td>{escape(r['source'])}</td><td>{escape(r['frequency'])}</td>"
                        f"<td>{escape(r['last'])}</td><td>{escape(r['age'])}</td>"
                        f"<td><span class='badge {r['state']}'>{r['state'].upper()}</span></td>"
                        f"<td class='num'>{r['count']:,}</td><td class='num'>{r['revisions']:,}</td></tr>")

    issue_rows = "".join(
        f"<tr><td>{escape(i['created_at'])}</td><td class='mono'>{escape(i['series_id'])}</td>"
        f"<td>{escape(i['issue_type'])}</td><td>{escape(i['detail'])}</td></tr>"
        for i in ctx["recent_issues"]) or "<tr><td colspan='4' class='muted'>No issues recorded.</td></tr>"

    cap_cards = "".join(
        f"<div class='card cap'><h4>{escape(t)}</h4><p>{escape(d)}</p></div>"
        for t, d in CAPABILITIES)

    chart_divs, chart_configs = "", []
    for c in ctx["charts"]:
        if c.get("empty"):
            chart_divs += (f"<div class='card chart'><h3>{escape(c['title'])}</h3>"
                           f"<p class='muted'>No data ingested for this series yet.</p></div>")
            continue
        chart_divs += (f"<div class='card chart'><h3>{escape(c['title'])} "
                       f"<span class='unit'>({escape(c['unit'])})</span></h3>"
                       f"<canvas id='chart_{c['id']}'></canvas></div>")
        chart_configs.append(c)

    totals = ctx["totals"]
    changes_html = _li(ctx["changes"], "changes")
    missing_html = _li(snap.get("missing", []), "neg")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Market Intelligence Platform - {escape(ctx['asset'])}</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.9/dist/chart.umd.min.js"></script>
<style>
  :root {{ --bg:#0f1420; --card:#1a2130; --border:#2a3347; --text:#dbe2ef; --muted:#8b96ab; }}
  * {{ box-sizing: border-box; }}
  body {{ margin:0; background:var(--bg); color:var(--text);
         font:14px/1.55 "Segoe UI", system-ui, sans-serif; padding:24px; }}
  h1 {{ font-size:22px; margin:0; }}
  h2 {{ font-size:16px; margin:34px 0 12px; color:#aab8d0; text-transform:uppercase;
        letter-spacing:.08em; border-bottom:1px solid var(--border); padding-bottom:6px; }}
  h3 {{ font-size:14px; margin:0 0 10px; }}
  h4 {{ margin:0 0 6px; font-size:13px; }}
  .muted {{ color:var(--muted); }}
  .mono {{ font-family:Consolas, monospace; font-size:12px; }}
  .num {{ text-align:right; font-family:Consolas, monospace; }}
  .unit {{ color:var(--muted); font-weight:normal; font-size:12px; }}
  header {{ display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px; }}
  .headline {{ display:flex; gap:10px; align-items:center; }}
  .pill {{ padding:6px 14px; border-radius:999px; font-weight:600; font-size:13px; }}
  .grid {{ display:grid; gap:14px; }}
  .grid.facts {{ grid-template-columns:repeat(auto-fill, minmax(300px, 1fr)); }}
  .grid.charts {{ grid-template-columns:repeat(auto-fill, minmax(430px, 1fr)); }}
  .grid.caps {{ grid-template-columns:repeat(auto-fill, minmax(320px, 1fr)); }}
  .grid.cols2 {{ grid-template-columns:1fr 1fr; }}
  @media (max-width:900px) {{ .grid.cols2 {{ grid-template-columns:1fr; }} }}
  .card {{ background:var(--card); border:1px solid var(--border); border-radius:10px; padding:16px; }}
  .card.chart canvas {{ max-height:240px; }}
  .fact-head {{ display:flex; justify-content:space-between; margin-bottom:6px; }}
  .fact-label {{ font-weight:600; }}
  .fact-detail {{ font-size:13px; }}
  .fact-meta {{ margin-top:8px; font-size:11px; color:var(--muted); }}
  .dir {{ font-size:15px; }}
  .dir-up {{ color:#66bb6a; }} .dir-down {{ color:#ef5350; }} .dir-flat {{ color:var(--muted); }}
  .badge {{ padding:2px 8px; border-radius:4px; font-size:11px; font-weight:600; }}
  .badge.ok {{ background:#1b5e2033; color:#81c784; }}
  .badge.stale {{ background:#e6510033; color:#ffb74d; }}
  .badge.missing {{ background:#b71c1c33; color:#e57373; }}
  table {{ width:100%; border-collapse:collapse; font-size:13px; }}
  th, td {{ text-align:left; padding:7px 10px; border-bottom:1px solid var(--border); }}
  th {{ color:var(--muted); font-weight:600; font-size:12px; }}
  ul {{ margin:6px 0; padding-left:20px; }}
  li {{ margin:4px 0; }}
  ul.pos li::marker {{ color:#66bb6a; }}
  ul.neg li::marker {{ color:#ef5350; }}
  ul.neu li::marker, ul.changes li::marker {{ color:var(--muted); }}
  .stats {{ display:flex; gap:22px; flex-wrap:wrap; font-size:13px; }}
  .stats b {{ font-size:19px; display:block; font-family:Consolas, monospace; }}
  footer {{ margin-top:36px; color:var(--muted); font-size:12px;
            border-top:1px solid var(--border); padding-top:12px; }}
</style>
</head>
<body>

<header>
  <div>
    <h1>Market Intelligence Platform &mdash; {escape(ctx['asset'])} Crude Oil</h1>
    <div class="muted">Snapshot as of {escape(snap['as_of'])} &middot; generated {escape(ctx['generated'])}
      &middot; sources: {escape(', '.join(ctx['sources']))}</div>
  </div>
  <div class="headline">
    <span class="pill" style="background:{bias_color}">Bias: {escape(bias)}</span>
    <span class="pill" style="background:#37474f">Confidence: {escape(assess['confidence'])}</span>
    {f'<span class="pill" style="background:#455a64">Supply/demand: {escape(assess["fundamental_balance"]["label"])}</span>' if assess.get('fundamental_balance', {}).get('present') else ''}
  </div>
</header>

<h2>Market State &mdash; Evidence</h2>
<div class="grid facts">{fact_cards}</div>

<h2>Narrative &mdash; Why</h2>
<div class="grid cols2">
  <div class="card">
    <h3>Factors aligned with the bias</h3>{_li(assess['supporting'], 'pos')}
    <h3 style="margin-top:14px">Counteracting factors</h3>{_li(assess['counteracting'], 'neg')}
  </div>
  <div class="card">
    <h3>Confidence: {escape(assess['confidence'])}</h3>
    {_li(assess['confidence_up'], 'pos')}
    {_li(assess['confidence_down'], 'neg')}
    <h3 style="margin-top:14px">What changed</h3>{changes_html}
    <h3 style="margin-top:14px">Missing inputs</h3>{missing_html}
  </div>
</div>

<h2>Charts &mdash; last 2 years</h2>
<div class="grid charts">{chart_divs}</div>

<h2>Data Status</h2>
<div class="card">
  <div class="stats" style="margin-bottom:14px">
    <span><b>{totals['obs']:,}</b> observations</span>
    <span><b>{totals['raw']:,}</b> raw payloads archived</span>
    <span><b>{totals['snaps']:,}</b> snapshots</span>
    <span><b>{totals['issues']:,}</b> quality findings</span>
  </div>
  <table>
    <tr><th>Series</th><th>Description</th><th>Source</th><th>Freq</th><th>Last obs</th>
        <th>Age</th><th>State</th><th># obs</th><th># revisions</th></tr>
    {status_rows}
  </table>
</div>

<h2>Recent Data Quality Findings</h2>
<div class="card">
  <table>
    <tr><th>When (UTC)</th><th>Series</th><th>Type</th><th>Detail</th></tr>
    {issue_rows}
  </table>
</div>

<h2>System Capabilities</h2>
<div class="grid caps">{cap_cards}</div>

<footer>
  Every claim on this panel is derived from a stored series and observation date.
  This is analytical state description, not a trade recommendation.
  See docs/PROJECT_MASTER_DOCUMENT.md and docs/adr/ for design decisions.
</footer>

<script>
const CHARTS = {json.dumps(chart_configs)};
Chart.defaults.color = "#8b96ab";
Chart.defaults.borderColor = "#2a3347";
for (const c of CHARTS) {{
  new Chart(document.getElementById("chart_" + c.id), {{
    type: "line",
    data: {{
      labels: c.labels,
      datasets: c.datasets.map(d => ({{
        label: d.label, data: d.data, borderColor: d.color,
        backgroundColor: d.fill ? d.color + "22" : "transparent",
        fill: !!d.fill, borderWidth: 1.5, pointRadius: 0, spanGaps: true, tension: 0.1,
      }})),
    }},
    options: {{
      animation: false, responsive: true, maintainAspectRatio: true, aspectRatio: 2.1,
      interaction: {{ mode: "index", intersect: false }},
      plugins: {{ legend: {{ display: c.datasets.length > 1, labels: {{ boxWidth: 10 }} }} }},
      scales: {{
        x: {{ ticks: {{ maxTicksLimit: 8, maxRotation: 0 }}, grid: {{ display: false }} }},
        y: {{ ticks: {{ maxTicksLimit: 6 }} }},
      }},
    }},
  }});
}}
</script>
</body>
</html>"""


def generate(conn: sqlite3.Connection, snapshot: dict[str, Any],
             assessment: dict[str, Any], changes: list[str],
             out_path: Path) -> Path:
    ctx = collect_context(conn, snapshot, assessment, changes)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(render_html(ctx), encoding="utf-8")
    return out_path
