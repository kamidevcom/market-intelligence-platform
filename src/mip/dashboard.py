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

from . import db
from . import dashboard_i18n as i18n
from .analytics import seasonal_band
from .config import ASSET, SERIES
from .narrative import BIAS_SCALE

CHART_WINDOW_DAYS = 730  # ~2 years

# Weekly stock series that get a 5-year seasonal band behind the current line.
SEASONAL_BAND_SERIES = {
    "wti.inventory.us_commercial",
    "wti.inventory.cushing",
    "wti.inventory.gasoline",
    "wti.inventory.distillate",
}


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
                    assessment: dict[str, Any], changes: list[str],
                    prev_assessment: dict[str, Any] | None = None,
                    history_rows: list[dict[str, Any]] | None = None) -> dict[str, Any]:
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

    # M1-M2 calendar spread (market structure) -------------------------------
    m2 = db.series_frame(conn, "wti.price.m2_close")
    if not m2.empty and not close.empty:
        common = close.index.intersection(m2.index)
        if len(common) >= 3:
            spread = (close[common] - m2[common]).sort_index()
            labels, values = _to_points(spread)
            charts.append({
                "id": "structure",
                "title": "M1-M2 Calendar Spread (backwardation > 0)",
                "unit": "USD/bbl", "labels": labels,
                "datasets": [{"label": "M1-M2 Calendar Spread (backwardation > 0)",
                              "data": values, "color": "#fff176",
                              "fill": True, "main": True}],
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
        datasets = [{"label": title, "data": values, "color": color,
                     "fill": True, "main": True}]
        # 5-year seasonal band behind the current line, where history allows.
        if sid in SEASONAL_BAND_SERIES:
            band = seasonal_band(db.series_frame(conn, sid))
            if band is not None:
                band = band.reindex(frame.index)
                def _col(name: str) -> list[float | None]:
                    return [None if pd.isna(v) else round(float(v), 2)
                            for v in band[name].values]
                if not band["smean"].dropna().empty:
                    datasets += [
                        {"label": "5y max", "data": _col("smax"), "color": "#8b96ab55"},
                        {"label": "5y min", "data": _col("smin"), "color": "#8b96ab55",
                         "fillTo": "-1"},
                        {"label": "5y mean", "data": _col("smean"), "color": "#8b96ab",
                         "dash": True},
                    ]
        charts.append({
            "id": sid.replace(".", "_"), "title": title, "unit": unit, "labels": labels,
            "datasets": datasets,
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
        "prev_assessment": prev_assessment,
        "changes": changes,
        "history": history_rows or [],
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

# Kept for backwards compatibility; canonical English strings live in dashboard_i18n.
CAPABILITIES = i18n.CAPABILITIES_EN


def _li(items: list[str], cls: str, empty_label: str = "None.") -> str:
    if not items:
        return f"<p class='muted'>{escape(empty_label)}</p>"
    return "<ul class='" + cls + "'>" + "".join(f"<li>{escape(i)}</li>" for i in items) + "</ul>"


def _driver_list(drivers: list[dict[str, Any]], lang: str,
                 empty_label: str, top: int = 3) -> str:
    """Ranked driver rows with a visible strength bar (explainable ranking)."""
    if not drivers:
        return f"<p class='muted'>{escape(empty_label)}</p>"
    rows = ""
    for d in drivers[:top]:
        label = i18n.t_fact_label(d["id"], d["label"], lang)
        width = max(6, round(d["strength"] * 100))
        rows += f"""
        <div class='driver'>
          <div class='driver-row'>
            <span>{escape(label)}</span>
            <span class='mono muted'>{escape(d['strength_basis'])}</span>
          </div>
          <div class='bar'><div class='bar-fill' style='width:{width}%'></div></div>
        </div>"""
    return rows


def render_html(ctx: dict[str, Any], lang: str = "en") -> str:
    snap, assess = ctx["snapshot"], ctx["assessment"]
    s = i18n.ui(lang)
    bias_key = assess["bias"]
    bias_display = i18n.t_bias(bias_key, lang)
    conf_display = i18n.t_confidence(assess["confidence"], lang)
    bias_color = BIAS_COLORS.get(bias_key, "#616161")
    charts = i18n.localize_charts(ctx["charts"], lang)
    html_lang = "fa" if lang == "fa" else "en"
    facts_by_id = {f["id"]: f for f in snap["facts"]}
    bal = assess.get("fundamental_balance") or {}

    # --- Market overview -----------------------------------------------------
    pt = facts_by_id.get("price_trend")
    regime_key = {"up": "regime_up", "down": "regime_down", "flat": "regime_flat"}.get(
        pt["direction"] if pt else "", "regime_unknown")
    regime = s[regime_key]
    balance_key = bal["label"] if bal.get("present") else "unknown (no fundamental data)"
    balance_display = i18n.t_balance(balance_key, lang)

    risks: list[str] = []
    vol_fact = facts_by_id.get("implied_vol") or facts_by_id.get("realized_vol")
    if vol_fact and vol_fact.get("percentile") is not None and vol_fact["percentile"] >= 80:
        risks.append(s["risk_vol"].format(pct=f"{vol_fact['percentile']:.0f}"))
    if snap.get("missing"):
        risks.append(s["risk_missing"].format(n=len(snap["missing"])))
    if snap.get("stale_series"):
        risks.append(s["risk_stale"].format(n=len(snap["stale_series"])))
    risks_html = _li(risks, "neg", s["risk_none"])

    bull_html = _driver_list(assess.get("drivers_bullish", []), lang, s["none"])
    bear_html = _driver_list(assess.get("drivers_bearish", []), lang, s["none"])

    # --- What changed: previous vs current state -------------------------------
    prev = ctx.get("prev_assessment")
    if prev:
        prev_line = s["prev_state"].format(bias=i18n.t_bias(prev["bias"], lang),
                                           confidence=i18n.t_confidence(prev["confidence"], lang))
        curr_line = s["curr_state"].format(bias=bias_display, confidence=conf_display)
        state_cmp = (f"<p class='state-cmp'><span class='muted'>{escape(prev_line)}</span>"
                     f"<br><b>{escape(curr_line)}</b></p>")
    else:
        state_cmp = f"<p class='muted'>{escape(s['no_prev_state'])}</p>"

    # --- Bias evolution --------------------------------------------------------
    history = ctx.get("history", [])
    evo_chart = None
    transitions: list[str] = []
    if len(history) >= 2:
        y_labels = {v: i18n.t_bias(k, lang) for k, v in BIAS_SCALE.items()}
        evo_chart = {
            "id": "bias_evolution",
            "title": i18n.t_chart_title("bias_evolution", "Bias Evolution Over Time", lang),
            "unit": "", "labels": [r["date"] for r in history],
            "datasets": [{"label": s["chart_bias"],
                          "data": [r["bias_scale"] for r in history],
                          "color": "#4fc3f7", "stepped": True}],
            "yMin": -2.5, "yMax": 2.5, "yLabels": y_labels,
        }
        transitions = [f"{r['date']}: " + "; ".join(r["changes"])
                       for r in history if r["changes"]]

    fact_cards = ""
    arrow = {"up": "&#9650;", "down": "&#9660;", "flat": "&#9644;"}
    for f in snap["facts"]:
        stale_badge = (f"<span class='badge stale'>{escape(i18n.t_state('STALE', lang))}</span>"
                       if f.get("stale") else "")
        # Percentile numeral stays English/Latin; only the title-side label changes.
        pct = f" &middot; {f['percentile']:.0f}th pct" if f.get("percentile") is not None else ""
        label = i18n.t_fact_label(f["id"], f["label"], lang)
        fact_cards += f"""
        <div class='card fact'>
          <div class='fact-head'>
            <span class='fact-label'>{escape(label)}</span>
            <span class='dir dir-{f['direction']}'>{arrow.get(f['direction'], '')}</span>
          </div>
          <div class='fact-detail'>{escape(f['detail'])}{pct}</div>
          <div class='fact-meta'>{escape(s['fact_meta'].format(series_id=f['series_id'], as_of=f['as_of']))} {stale_badge}</div>
        </div>"""

    status_rows = ""
    for r in ctx["status_rows"]:
        desc = i18n.t_series_desc(r["series_id"], r["description"], lang)
        state_label = i18n.t_state(r["state"], lang)
        status_rows += (f"<tr><td class='mono'>{escape(r['series_id'])}</td>"
                        f"<td>{escape(desc)}</td>"
                        f"<td>{escape(r['source'])}</td><td>{escape(r['frequency'])}</td>"
                        f"<td>{escape(r['last'])}</td><td>{escape(r['age'])}</td>"
                        f"<td><span class='badge {r['state']}'>{escape(state_label)}</span></td>"
                        f"<td class='num'>{r['count']:,}</td><td class='num'>{r['revisions']:,}</td></tr>")

    issue_rows = "".join(
        f"<tr><td>{escape(i['created_at'])}</td><td class='mono'>{escape(i['series_id'])}</td>"
        f"<td>{escape(i['issue_type'])}</td><td>{escape(i['detail'])}</td></tr>"
        for i in ctx["recent_issues"]) or (
        f"<tr><td colspan='4' class='muted'>{escape(s['no_issues'])}</td></tr>")

    cap_cards = "".join(
        f"<div class='card cap'><h4>{escape(t)}</h4><p>{escape(d)}</p></div>"
        for t, d in i18n.capabilities(lang))

    chart_divs, chart_configs = "", []
    for c in charts:
        if c.get("empty"):
            chart_divs += (f"<div class='card chart'><h3>{escape(c['title'])}</h3>"
                           f"<p class='muted'>{escape(s['no_data'])}</p></div>")
            continue
        chart_divs += (f"<div class='card chart'><h3>{escape(c['title'])} "
                       f"<span class='unit'>({escape(c['unit'])})</span></h3>"
                       f"<canvas id='chart_{c['id']}'></canvas></div>")
        chart_configs.append(c)

    totals = ctx["totals"]
    changes_html = _li(ctx["changes"], "changes", s["none"])
    missing_html = _li(snap.get("missing", []), "neg", s["none"])

    if evo_chart is not None:
        chart_configs.append(evo_chart)
        evolution_html = (
            "<div class='grid cols2'>"
            f"<div class='card chart'><h3>{escape(evo_chart['title'])}</h3>"
            "<canvas id='chart_bias_evolution'></canvas></div>"
            f"<div class='card'><h3>{escape(s['h_transitions'])}</h3>"
            f"{_li(transitions, 'changes', s['none'])}</div></div>"
        )
    else:
        evolution_html = (f"<div class='card'><p class='muted'>"
                          f"{escape(s['evo_empty'])}</p></div>")

    balance_pill = ""
    if bal.get("present"):
        bal_label = i18n.t_balance(bal["label"], lang)
        balance_pill = (
            f'<span class="pill" style="background:#455a64">'
            f'{escape(s["pill_balance"].format(value=bal_label))}</span>')

    return f"""<!DOCTYPE html>
<html lang="{html_lang}">
<head>
<meta charset="utf-8">
<title>{escape(s['page_title'].format(asset=ctx['asset']))}</title>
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
  .ov-item {{ display:flex; justify-content:space-between; gap:12px; padding:6px 0;
              border-bottom:1px solid var(--border); }}
  .driver {{ margin:8px 0; }}
  .driver-row {{ display:flex; justify-content:space-between; gap:10px; font-size:13px; }}
  .bar {{ height:5px; background:#2a3347; border-radius:3px; margin-top:4px; }}
  .bar-fill {{ height:100%; background:#4fc3f7; border-radius:3px; }}
  .state-cmp {{ margin:0 0 10px; }}
  .stats {{ display:flex; gap:22px; flex-wrap:wrap; font-size:13px; }}
  .stats b {{ font-size:19px; display:block; font-family:Consolas, monospace; }}
  footer {{ margin-top:36px; color:var(--muted); font-size:12px;
            border-top:1px solid var(--border); padding-top:12px; }}
</style>
</head>
<body>

<header>
  <div>
    <h1>{escape(s['h1'].format(asset=ctx['asset']))}</h1>
    <div class="muted">{escape(s['subtitle'].format(
        as_of=snap['as_of'], generated=ctx['generated'],
        sources=', '.join(ctx['sources'])))}</div>
  </div>
  <div class="headline">
    <span class="pill" style="background:{bias_color}">{escape(s['pill_bias'].format(value=bias_display))}</span>
    <span class="pill" style="background:#37474f">{escape(s['pill_confidence'].format(value=conf_display))}</span>
    {balance_pill}
  </div>
</header>

<h2>{escape(s['sec_overview'])}</h2>
<div class="grid cols2">
  <div class="card">
    <div class="ov-item"><span class="muted">{escape(s['ov_regime'])}</span><b>{escape(regime)}</b></div>
    <div class="ov-item"><span class="muted">{escape(s['ov_balance'])}</span><b>{escape(balance_display)}</b></div>
    <h3 style="margin-top:14px">{escape(s['ov_risks'])}</h3>{risks_html}
  </div>
  <div class="card">
    <h3>{escape(s['ov_top_bull'])}</h3>{bull_html}
    <h3 style="margin-top:14px">{escape(s['ov_top_bear'])}</h3>{bear_html}
  </div>
</div>

<h2>{escape(s['sec_evidence'])}</h2>
<div class="grid facts">{fact_cards}</div>

<h2>{escape(s['sec_narrative'])}</h2>
<div class="grid cols2">
  <div class="card">
    <h3>{escape(s['h_aligned'])}</h3>{_li(assess['supporting'], 'pos', s['none'])}
    <h3 style="margin-top:14px">{escape(s['h_counter'])}</h3>{_li(assess['counteracting'], 'neg', s['none'])}
  </div>
  <div class="card">
    <h3>{escape(s['h_confidence'].format(value=conf_display))}</h3>
    {_li(assess['confidence_up'], 'pos', s['none'])}
    {_li(assess['confidence_down'], 'neg', s['none'])}
    <h3 style="margin-top:14px">{escape(s['h_missing'])}</h3>{missing_html}
  </div>
</div>

<h2>{escape(s['h_changed'])}</h2>
<div class="card">
  {state_cmp}
  {changes_html}
</div>

<h2>{escape(s['sec_evolution'])}</h2>
{evolution_html}

<h2>{escape(s['sec_charts'])}</h2>
<div class="grid charts">{chart_divs}</div>

<h2>{escape(s['sec_status'])}</h2>
<div class="card">
  <div class="stats" style="margin-bottom:14px">
    <span><b>{totals['obs']:,}</b> {escape(s['stat_obs'])}</span>
    <span><b>{totals['raw']:,}</b> {escape(s['stat_raw'])}</span>
    <span><b>{totals['snaps']:,}</b> {escape(s['stat_snaps'])}</span>
    <span><b>{totals['issues']:,}</b> {escape(s['stat_issues'])}</span>
  </div>
  <table>
    <tr><th>{escape(s['th_series'])}</th><th>{escape(s['th_description'])}</th>
        <th>{escape(s['th_source'])}</th><th>{escape(s['th_freq'])}</th>
        <th>{escape(s['th_last'])}</th><th>{escape(s['th_age'])}</th>
        <th>{escape(s['th_state'])}</th><th>{escape(s['th_count'])}</th>
        <th>{escape(s['th_revisions'])}</th></tr>
    {status_rows}
  </table>
</div>

<h2>{escape(s['sec_quality'])}</h2>
<div class="card">
  <table>
    <tr><th>{escape(s['th_when'])}</th><th>{escape(s['th_series'])}</th>
        <th>{escape(s['th_type'])}</th><th>{escape(s['th_detail'])}</th></tr>
    {issue_rows}
  </table>
</div>

<h2>{escape(s['sec_capabilities'])}</h2>
<div class="grid caps">{cap_cards}</div>

<footer>
  {escape(s['footer'])}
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
        backgroundColor: d.fillTo !== undefined ? "#8b96ab18"
                       : (d.fill ? d.color + "22" : "transparent"),
        fill: d.fillTo !== undefined ? d.fillTo : !!d.fill,
        borderDash: d.dash ? [5, 4] : undefined,
        stepped: !!d.stepped,
        borderWidth: 1.5, pointRadius: 0, spanGaps: true, tension: 0.1,
      }})),
    }},
    options: {{
      animation: false, responsive: true, maintainAspectRatio: true, aspectRatio: 2.1,
      interaction: {{ mode: "index", intersect: false }},
      plugins: {{ legend: {{ display: c.datasets.length > 1, labels: {{ boxWidth: 10 }} }} }},
      scales: {{
        x: {{ ticks: {{ maxTicksLimit: 8, maxRotation: 0 }}, grid: {{ display: false }} }},
        y: c.yLabels
          ? {{ min: c.yMin, max: c.yMax,
               ticks: {{ stepSize: 1, autoSkip: false,
                         callback: v => c.yLabels[v] !== undefined ? c.yLabels[v] : "" }} }}
          : {{ ticks: {{ maxTicksLimit: 6 }} }},
      }},
    }},
  }});
}}
</script>
</body>
</html>"""


def generate(conn: sqlite3.Connection, snapshot: dict[str, Any],
             assessment: dict[str, Any], changes: list[str],
             out_dir: Path, langs: list[str] | None = None,
             prev_assessment: dict[str, Any] | None = None,
             history_rows: list[dict[str, Any]] | None = None) -> dict[str, Path]:
    """Write dashboard HTML for each requested language. Returns {lang: path}."""
    langs = langs or ["en", "fa"]
    ctx = collect_context(conn, snapshot, assessment, changes,
                          prev_assessment=prev_assessment,
                          history_rows=history_rows)
    out_dir.mkdir(parents=True, exist_ok=True)
    written: dict[str, Path] = {}
    for lang in langs:
        name = "dashboard.html" if lang == "en" else f"dashboard-{lang}.html"
        path = out_dir / name
        path.write_text(render_html(ctx, lang=lang), encoding="utf-8")
        written[lang] = path
    return written
