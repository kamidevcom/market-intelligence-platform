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
from . import scenarios as scenarios_mod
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


def _normalize_0_100(values: list[float | None]) -> list[float | None]:
    """Map a series onto 0..100 within its own window so heterogeneous units overlay."""
    nums = [v for v in values if v is not None]
    if len(nums) < 2:
        return [None] * len(values)
    lo, hi = min(nums), max(nums)
    if hi == lo:
        return [50.0 if v is not None else None for v in values]
    return [None if v is None else round((v - lo) / (hi - lo) * 100, 2) for v in values]


# Catalog of overlayable series: (id, english title, unit, color, default_on).
OVERLAY_SERIES: list[tuple[str, str, str, str, bool]] = [
    ("wti.price.close", "WTI Front-Month Close (CL=F)", "USD/bbl", "#4fc3f7", True),
    ("wti.price.spot", "WTI Spot, Cushing", "USD/bbl", "#7986cb", False),
    ("structure", "M1-M2 Calendar Spread", "USD/bbl", "#fff176", False),
    ("wti.vol.ovx", "Implied Volatility (OVX)", "index", "#ef5350", False),
    ("wti.inventory.us_commercial", "US Commercial Crude Inventories", "kbbl", "#66bb6a", True),
    ("wti.inventory.cushing", "Cushing Crude Stocks", "kbbl", "#4db6ac", False),
    ("wti.inventory.spr", "Strategic Petroleum Reserve", "kbbl", "#a1887f", False),
    ("wti.inventory.gasoline", "US Gasoline Stocks", "kbbl", "#f06292", False),
    ("wti.inventory.distillate", "US Distillate Stocks", "kbbl", "#ce93d8", False),
    ("wti.supply.us_production", "US Crude Production", "kbbl/d", "#ffd54f", False),
    ("wti.supply.opec_production", "OPEC Crude Production (EIA STEO)", "Mbbl/d", "#ffab91", False),
    ("wti.supply.refinery_util", "Refinery Utilization", "%", "#90caf9", False),
    ("wti.trade.imports", "US Crude Imports", "kbbl/d", "#80cbc4", False),
    ("wti.trade.exports", "US Crude Exports", "kbbl/d", "#bcaaa4", False),
    ("wti.positioning.mm_net", "Managed Money Net Positioning", "contracts", "#26c6da", False),
    ("wti.positioning.open_interest", "Open Interest (WTI futures)", "contracts", "#8d6e63", False),
    ("macro.usd.broad", "Broad US Dollar Index", "index", "#9ccc65", False),
    ("macro.rates.fedfunds", "Effective Fed Funds Rate", "%", "#ff8a65", False),
    ("macro.rates.t10y2y", "US 10y-2y Treasury Spread", "percent", "#81d4fa", False),
    ("macro.financial.nfci", "US Financial Conditions (NFCI)", "index", "#ffcc80", False),
    ("macro.labor.unrate", "US Unemployment Rate", "%", "#ef9a9a", False),
    ("macro.china.pmi", "China Manufacturing PMI", "index", "#a5d6a7", False),
    ("macro.china.crude_imports", "China Crude Import Value", "bln USD", "#80cbc4", False),
]

# Preset overlays: analytical combinations (ids match overlay series after "." -> "_").
# "custom" is handled in the UI as free checkbox mode, not listed here as series.
OVERLAY_PRESETS: list[dict[str, Any]] = [
    {
        "id": "fundamentals",
        "series": ["wti_price_close", "wti_inventory_us_commercial", "structure"],
    },
    {
        "id": "structure",
        "series": ["wti_price_close", "structure"],
    },
    {
        "id": "volatility",
        "series": ["wti_price_close", "wti_vol_ovx"],
    },
    {
        "id": "positioning",
        "series": ["wti_price_close", "wti_positioning_mm_net"],
    },
    {
        "id": "dollar",
        "series": ["wti_price_close", "macro_usd_broad"],
    },
    {
        "id": "demand",
        "series": ["wti_supply_refinery_util", "wti_inventory_gasoline",
                   "wti_inventory_distillate"],
    },
    {
        "id": "supply",
        "series": ["wti_supply_us_production", "wti_inventory_us_commercial"],
    },
    {
        "id": "china",
        "series": ["wti_price_close", "macro_china_pmi", "macro_china_crude_imports"],
    },
    {
        "id": "recession",
        "series": ["wti_price_close", "macro_rates_t10y2y", "macro_financial_nfci",
                   "macro_labor_unrate"],
    },
]


def _build_overlay(conn: sqlite3.Connection, close: pd.Series) -> dict[str, Any]:
    """Build an interactive overlay catalog: union date axis + normalized series."""
    frames: dict[str, pd.Series] = {}
    for sid, _title, _unit, _color, _default in OVERLAY_SERIES:
        if sid == "structure":
            m2 = db.series_frame(conn, "wti.price.m2_close")
            if not m2.empty and not close.empty:
                common = close.index.intersection(m2.index)
                if len(common) >= 3:
                    frames[sid] = (close[common] - m2[common]).sort_index()
            continue
        frame = _chart_series(conn, sid)
        if not frame.empty:
            frames[sid] = frame

    if not frames:
        return {"labels": [], "series": []}

    # Common date axis so daily and weekly series can share one chart.
    all_dates = sorted({ts.date().isoformat() for fr in frames.values() for ts in fr.index})
    series_out: list[dict[str, Any]] = []
    for sid, title, unit, color, default_on in OVERLAY_SERIES:
        fr = frames.get(sid)
        if fr is None:
            continue
        by_date = {ts.date().isoformat(): float(v) for ts, v in fr.items()}
        raw = [round(by_date[d], 4) if d in by_date else None for d in all_dates]
        series_out.append({
            "id": sid.replace(".", "_"),
            "title": title,
            "unit": unit,
            "color": color,
            "default": default_on,
            "raw": raw,
            "norm": _normalize_0_100(raw),
        })
    return {"labels": all_dates, "series": series_out}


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
        ("macro.rates.t10y2y", "US 10y-2y Treasury Spread", "%", "#81d4fa"),
        ("macro.financial.nfci", "US Financial Conditions (NFCI)", "index", "#ffcc80"),
        ("macro.labor.unrate", "US Unemployment Rate", "%", "#ef9a9a"),
        ("macro.china.pmi", "China Manufacturing PMI", "index", "#a5d6a7"),
        ("macro.china.crude_imports", "China Crude Import Value", "bln USD", "#80cbc4"),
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
        "scenarios": scenarios_mod.build(snapshot, assessment),
        "overlay": _build_overlay(conn, close),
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

# Brighter accents for KPI values on the dark panel (readable text, not fills).
BIAS_ACCENT = {
    "bullish": "#4cc38a", "moderately bullish": "#7fd1a3",
    "neutral / mixed": "#9fb0c9",
    "moderately bearish": "#f0a1a4", "bearish": "#f16a6f",
}
BALANCE_ACCENT = {
    "tightening": "#4cc38a", "loosening": "#f16a6f",
    "balanced / mixed": "#9fb0c9",
}
MACRO_ACCENT = {
    "supportive for oil demand": "#4cc38a", "headwind for oil demand": "#f16a6f",
    "mixed / inconclusive": "#9fb0c9",
}
REGIME_ACCENT = {"up": "#4cc38a", "down": "#f16a6f", "flat": "#9fb0c9"}
NEUTRAL_ACCENT = "#9fb0c9"
CONFIDENCE_ACCENT = "#5aa2ff"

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
    html_dir = "rtl" if lang == "fa" else "ltr"
    facts_by_id = {f["id"]: f for f in snap["facts"]}
    bal = assess.get("fundamental_balance") or {}
    macro_bal = assess.get("macro_balance") or {}
    macro_rel = assess.get("macro_relevance") or {}

    # --- Market overview -----------------------------------------------------
    pt = facts_by_id.get("price_trend")
    regime_key = {"up": "regime_up", "down": "regime_down", "flat": "regime_flat"}.get(
        pt["direction"] if pt else "", "regime_unknown")
    regime = s[regime_key]
    balance_key = bal["label"] if bal.get("present") else "unknown (no fundamental data)"
    balance_display = i18n.t_balance(balance_key, lang)
    macro_key = macro_bal["label"] if macro_bal.get("present") else "unknown (no Phase-3 macro data)"
    macro_display = i18n.t_macro_balance(macro_key, lang)
    rel_key = macro_rel.get("label") or "unavailable"
    rel_display = i18n.t_macro_relevance(rel_key, lang)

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

    # --- Curated events --------------------------------------------------------
    event_rows_html = ""
    for e in snap.get("events") or []:
        event_rows_html += (
            f"<tr><td>{escape(e['event_date'])}</td>"
            f"<td>{escape(e['event_type'])}</td>"
            f"<td>{escape(e['polarity'])}</td>"
            f"<td>{escape(e['importance'])}</td>"
            f"<td><b>{escape(e['title'])}</b><br>"
            f"<span class='muted'>{escape(e.get('summary') or '')}</span></td></tr>"
        )
    if event_rows_html:
        events_html = f"""
<div class="card">
  <table>
    <tr><th>{escape(s['th_event_date'])}</th><th>{escape(s['th_event_type'])}</th>
        <th>{escape(s['th_polarity'])}</th><th>{escape(s['th_importance'])}</th>
        <th>{escape(s['th_title'])}</th></tr>
    {event_rows_html}
  </table>
</div>"""
    else:
        events_html = (f"<div class='card'><p class='muted'>"
                       f"{escape(s['events_empty'])}</p></div>")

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

    # --- Overlay: presets + custom checkbox panel -----------------------------
    overlay = ctx.get("overlay") or {"labels": [], "series": []}
    overlay_series = []
    available_ids = set()
    for ser in overlay.get("series", []):
        ss = dict(ser)
        ss["title"] = i18n.t_chart_title(ser["id"], ser["title"], lang)
        overlay_series.append(ss)
        available_ids.add(ser["id"])
    overlay_payload = {"labels": overlay.get("labels", []), "series": overlay_series}

    # Only expose presets whose series are actually present in the data.
    presets_for_js = []
    preset_btns = ""
    for p in OVERLAY_PRESETS:
        ids = [sid for sid in p["series"] if sid in available_ids]
        if len(ids) < 2:
            continue
        presets_for_js.append({"id": p["id"], "series": ids})
        label = s[f"overlay_preset_{p['id']}"]
        hint = s[f"overlay_preset_{p['id']}_hint"]
        preset_btns += (
            f"<button type='button' class='ov-preset' data-preset='{escape(p['id'])}' "
            f"title='{escape(hint)}'>{escape(label)}</button>"
        )
    preset_btns += (
        f"<button type='button' class='ov-preset' data-preset='custom'>"
        f"{escape(s['overlay_custom'])}</button>"
    )
    overlay_payload["presets"] = presets_for_js

    checks = ""
    for ser in overlay_series:
        checks += (
            f"<label class='ov-check' style='--c:{escape(ser['color'])}'>"
            f"<input type='checkbox' data-overlay-id='{escape(ser['id'])}'>"
            f"<span>{escape(ser['title'])}</span>"
            f"<span class='unit'>{escape(ser['unit'])}</span></label>"
        )
    if not overlay_series:
        overlay_html = (f"<div class='card'><p class='muted'>{escape(s['no_data'])}</p></div>")
    else:
        overlay_html = f"""
<div class="card overlay">
  <p class="muted" style="margin-top:0">{escape(s['overlay_hint'])}</p>
  <div class="ov-presets" role="group" aria-label="{escape(s['overlay_presets_label'])}">
    {preset_btns}
  </div>
  <p id="ov-hint" class="muted ov-active-hint"></p>
  <div id="ov-custom" class="ov-custom" hidden>
    <div class="ov-toolbar">
      <button type="button" id="ov-all">{escape(s['overlay_select_all'])}</button>
      <button type="button" id="ov-clear">{escape(s['overlay_clear'])}</button>
    </div>
    <div class="ov-checks">{checks}</div>
  </div>
  <canvas id="chart_overlay" height="120"></canvas>
  <p id="ov-empty" class="muted" style="display:none">{escape(s['overlay_empty'])}</p>
</div>"""

    # Localized hint strings for JS (preset id -> tip text).
    overlay_hints = {p["id"]: s[f"overlay_preset_{p['id']}_hint"] for p in OVERLAY_PRESETS}
    overlay_hint_fmt = s["overlay_active_hint"]
    default_preset = (presets_for_js[0]["id"] if presets_for_js else "custom")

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

    # --- KPI hero strip (headline numbers, financial-panel style) -------------
    regime_dir = pt["direction"] if pt else ""
    kpi_defs = [
        (s["kpi_bias"], bias_display, BIAS_ACCENT.get(bias_key, NEUTRAL_ACCENT)),
        (s["kpi_confidence"], conf_display, CONFIDENCE_ACCENT),
        (s["ov_balance"], balance_display, BALANCE_ACCENT.get(balance_key, NEUTRAL_ACCENT)),
        (s["ov_macro"], macro_display, MACRO_ACCENT.get(macro_key, NEUTRAL_ACCENT)),
        (s["ov_regime"], regime, REGIME_ACCENT.get(regime_dir, NEUTRAL_ACCENT)),
    ]
    kpi_html = "".join(
        f"<div class='kpi' style='--accent-col:{c}'>"
        f"<span class='kpi-label'>{escape(label)}</span>"
        f"<span class='kpi-value' style='color:{c}'>{escape(value)}</span></div>"
        for label, value, c in kpi_defs)

    # --- Scenarios (ADR-0015) --------------------------------------------------
    scn_data = ctx.get("scenarios") or {"scenarios": [], "contradictions": []}
    scn_title_key = {"bullish": "scn_bullish", "bearish": "scn_bearish",
                     "base": "scn_base"}
    scn_align_key = {"aligned": "scn_aligned", "contrary": "scn_contrary",
                     "base": "scn_default"}
    scn_color = {"bullish": "#4cc38a", "bearish": "#f16a6f", "base": "#9fb0c9"}
    scn_cards = ""
    for scn in scn_data["scenarios"]:
        tag_cls = " aligned" if scn["alignment"] == "aligned" else ""
        scn_cards += f"""
    <div class='card scn' style='--scn-col:{scn_color[scn["id"]]}'>
      <div class='scn-head'>
        <span class='scn-title'>{escape(s[scn_title_key[scn["id"]]])}</span>
        <span class='scn-tag{tag_cls}'>{escape(s[scn_align_key[scn["alignment"]]])}</span>
      </div>
      <p class='scn-thesis'>{escape(scn['thesis'])}</p>
      <h4>{escape(s['scn_evidence'])}</h4>
      {_li(scn['evidence'], 'pos', s['none'])}
      <h4>{escape(s['scn_catalysts'])}</h4>
      {_li(scn['catalysts'], 'neu', s['none'])}
      <h4>{escape(s['scn_invalidation'])}</h4>
      {_li(scn['invalidation'], 'neg', s['none'])}
    </div>"""
    contra_items = [c["description"] for c in scn_data["contradictions"]]
    contra_html = _li(contra_items, "neg", s["scn_no_contradictions"])
    scenarios_html = f"""
<p class='muted' style='margin:0 0 12px'>{escape(s['scn_hint'])}</p>
<div class='grid scn3'>{scn_cards}</div>
<div class='card' style='margin-top:16px'>
  <h3>{escape(s['scn_contradictions'])}</h3>
  {contra_html}
</div>"""

    # --- Sticky section navigation --------------------------------------------
    nav_items = [
        ("overview", s["sec_overview"]), ("evidence", s["sec_evidence"]),
        ("narrative", s["sec_narrative"]), ("scenarios", s["sec_scenarios"]),
        ("events", s["sec_events"]),
        ("changed", s["h_changed"]), ("evolution", s["sec_evolution"]),
        ("overlay", s["sec_overlay"]), ("charts", s["sec_charts"]),
    ]
    nav_html = "".join(f"<a href='#{i}'>{escape(label)}</a>" for i, label in nav_items)

    # Compact logo mark from the asset symbol.
    logo_text = escape((ctx["asset"] or "WTI").split()[0][:3].upper())

    # Soft English UI font; Sahel for Persian (CDN).
    if lang == "fa":
        font_links = (
            '<link rel="stylesheet" '
            'href="https://cdn.jsdelivr.net/gh/rastikerdar/sahel-font@v3.4.0/dist/font-face.css">'
        )
        body_font = '"Sahel","Tahoma",sans-serif'
    else:
        font_links = (
            '<link rel="preconnect" href="https://fonts.googleapis.com">'
            '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
            '<link href="https://fonts.googleapis.com/css2?family=Nunito+Sans:ital,opsz,wght@0,6..12,400;0,6..12,600;0,6..12,700;1,6..12,400&display=swap" rel="stylesheet">'
        )
        body_font = '"Nunito Sans","Segoe UI",system-ui,sans-serif'

    return f"""<!DOCTYPE html>
<html lang="{html_lang}" dir="{html_dir}">
<head>
<meta charset="utf-8">
<title>{escape(s['page_title'].format(asset=ctx['asset']))}</title>
{font_links}
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.9/dist/chart.umd.min.js"></script>
<style>
  :root {{ --bg:#0f1420; --card:#1a2130; --border:#2a3347; --text:#dbe2ef; --muted:#8b96ab; }}
  * {{ box-sizing: border-box; }}
  body {{ margin:0; background:var(--bg); color:var(--text);
         font:14px/1.55 {body_font}; padding:24px; }}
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
  .overlay .ov-toolbar {{ display:flex; gap:8px; margin-bottom:10px; }}
  .overlay .ov-toolbar button,
  .overlay .ov-preset {{
    background:#2a3347; color:var(--text); border:1px solid var(--border);
    border-radius:6px; padding:6px 12px; cursor:pointer; font-size:12px;
  }}
  .overlay .ov-toolbar button:hover,
  .overlay .ov-preset:hover {{ background:#37474f; }}
  .overlay .ov-preset.active {{
    background:#1565c0; border-color:#42a5f5; font-weight:600;
  }}
  .ov-presets {{ display:flex; flex-wrap:wrap; gap:8px; margin-bottom:8px; }}
  .ov-active-hint {{ min-height:1.2em; margin:0 0 10px; font-size:12px; }}
  .ov-custom {{ margin-bottom:10px; }}
  .ov-checks {{
    display:flex; flex-wrap:wrap; gap:6px 14px; margin-bottom:14px;
    max-height:140px; overflow-y:auto; padding:4px 0;
  }}
  .ov-check {{
    display:inline-flex; align-items:center; gap:6px; font-size:12px;
    cursor:pointer; user-select:none;
  }}
  .ov-check input {{ accent-color: var(--c, #4fc3f7); }}
  .ov-check span.unit {{ color:var(--muted); font-size:11px; }}
  .overlay canvas {{ max-height:360px; }}
  .stats {{ display:flex; gap:22px; flex-wrap:wrap; font-size:13px; }}
  .stats b {{ font-size:19px; display:block; font-family:Consolas, monospace; }}
  footer {{ margin-top:36px; color:var(--muted); font-size:12px;
            border-top:1px solid var(--border); padding-top:12px; }}

  /* ---- Modern financial-panel theme (overrides the base rules above) ---- */
  :root {{
    --bg:#0a0d14; --card:#121826; --panel:#121826; --panel-2:#161d2c; --elev:#1b2334;
    --border:#212b3e; --border-soft:#1a2231;
    --text:#e8edf7; --muted:#8b97ae;
    --accent:#4c9ffe; --accent-soft:#4c9ffe22;
    --radius:14px;
    --shadow:0 1px 2px rgba(0,0,0,.35), 0 12px 30px -14px rgba(0,0,0,.6);
  }}
  body {{
    margin:0; padding:0; background:var(--bg); color:var(--text);
    font:14px/1.6 {body_font};
    background-image:radial-gradient(1200px 620px at 82% -12%, #16233b55, transparent 60%),
                     radial-gradient(1000px 520px at -8% -6%, #10203a44, transparent 55%);
    background-attachment:fixed;
  }}
  .appbar {{
    position:sticky; top:0; z-index:30;
    display:flex; align-items:center; justify-content:space-between; gap:16px;
    padding:13px 28px; background:rgba(10,13,20,.82);
    backdrop-filter:blur(10px); border-bottom:1px solid var(--border);
  }}
  .brand {{ display:flex; align-items:center; gap:14px; min-width:0; }}
  .logo {{
    flex:none; width:44px; height:44px; border-radius:12px; display:grid;
    place-items:center; font-weight:800; font-size:14px; color:#04121f;
    background:linear-gradient(135deg,#38bdf8,#4c9ffe);
    box-shadow:0 6px 18px -6px #4c9ffe88;
  }}
  .appbar h1 {{ font-size:18px; font-weight:700; margin:0; }}
  .appbar .subtitle {{ font-size:12px; margin-top:3px; color:var(--muted); }}
  .kpi-strip {{ display:grid; grid-template-columns:repeat(5,1fr); gap:12px; padding:18px 28px 2px; }}
  .kpi {{
    background:linear-gradient(180deg,var(--panel-2),var(--panel));
    border:1px solid var(--border); border-radius:var(--radius); padding:14px 16px;
    display:flex; flex-direction:column; gap:7px; box-shadow:var(--shadow);
    position:relative; overflow:hidden;
  }}
  .kpi::before {{ content:""; position:absolute; top:0; bottom:0; left:0; width:3px;
                  background:var(--accent-col,var(--accent)); }}
  .kpi-label {{ font-size:11px; text-transform:uppercase; letter-spacing:.08em; color:var(--muted); }}
  .kpi-value {{ font-size:18px; font-weight:700; line-height:1.2; }}
  @media (max-width:1100px) {{ .kpi-strip {{ grid-template-columns:repeat(2,1fr); }} }}
  @media (max-width:560px) {{ .kpi-strip {{ grid-template-columns:1fr; }} }}
  .section-nav {{
    position:sticky; top:71px; z-index:20; display:flex; gap:4px; overflow-x:auto;
    padding:11px 22px; margin:10px 0 2px; background:rgba(10,13,20,.72);
    backdrop-filter:blur(8px); border-top:1px solid var(--border-soft);
    border-bottom:1px solid var(--border);
  }}
  .section-nav a {{
    flex:none; color:var(--muted); text-decoration:none; font-size:12.5px; font-weight:600;
    padding:6px 12px; border-radius:999px; white-space:nowrap; border:1px solid transparent;
  }}
  .section-nav a:hover {{ color:var(--text); background:var(--elev); border-color:var(--border); }}
  .page {{ max-width:1460px; margin:0 auto; padding:8px 28px 40px; }}
  h2, details.section {{ scroll-margin-top:150px; }}
  h2 {{
    font-size:13px; font-weight:700; text-transform:uppercase; letter-spacing:.1em;
    color:var(--text); margin:34px 0 14px; padding:0; border:0;
    display:flex; align-items:center; gap:10px;
  }}
  h2::before {{ content:""; width:8px; height:8px; border-radius:2px;
                background:var(--accent); box-shadow:0 0 0 4px var(--accent-soft); }}
  .card {{
    background:linear-gradient(180deg,var(--panel-2),var(--panel));
    border:1px solid var(--border); border-radius:var(--radius); padding:18px;
    box-shadow:var(--shadow);
  }}
  .grid {{ gap:16px; }}
  .card h3 {{ color:#c4cfe4; }}
  th {{ text-transform:uppercase; letter-spacing:.05em; font-size:11px; }}
  th, td {{ border-bottom:1px solid var(--border-soft); }}
  tbody tr:hover td, table tr:hover td {{ background:#ffffff06; }}
  .pill {{ box-shadow:var(--shadow); }}
  .badge.ok {{ background:#0f3d2a; color:#5fe0a3; }}
  .badge.stale {{ background:#4a2f0a; color:#ffc266; }}
  .badge.missing {{ background:#4a1414; color:#ff8f8f; }}
  .bar {{ background:#26314a; }}
  .bar-fill {{ background:linear-gradient(90deg,#4c9ffe,#38bdf8); }}
  details.section {{ margin:22px 0; }}
  details.section > summary {{
    list-style:none; cursor:pointer; user-select:none; font-size:13px; font-weight:700;
    text-transform:uppercase; letter-spacing:.1em; color:var(--text);
    margin:0 0 14px; display:flex; align-items:center; gap:10px;
  }}
  details.section > summary::-webkit-details-marker {{ display:none; }}
  details.section > summary::before {{
    content:"\\25B8"; color:var(--accent); font-size:12px; transition:transform .15s ease;
  }}
  details.section[open] > summary::before {{ transform:rotate(90deg); }}
  .overlay .ov-preset.active {{
    background:linear-gradient(135deg,#2563eb,#4c9ffe); border-color:#5aa2ff;
  }}
  footer {{ margin-top:40px; }}
  /* Scenario cards (ADR-0015) */
  .grid.scn3 {{ grid-template-columns:repeat(auto-fit, minmax(320px, 1fr)); }}
  .card.scn {{ border-top:3px solid var(--scn-col, #9fb0c9); }}
  .scn-head {{ display:flex; justify-content:space-between; align-items:center;
               gap:10px; flex-wrap:wrap; margin-bottom:8px; }}
  .scn-title {{ font-weight:700; color:var(--scn-col, var(--text)); }}
  .scn-tag {{ font-size:11px; padding:3px 10px; border-radius:999px;
              background:var(--elev); color:var(--muted);
              border:1px solid var(--border); white-space:nowrap; }}
  .scn-tag.aligned {{ color:#5fe0a3; border-color:#2e7d5b; }}
  .scn-thesis {{ font-size:13px; color:#c4cfe4; margin:0 0 10px; }}
  .card.scn h4 {{ margin:12px 0 4px; font-size:11px; text-transform:uppercase;
                  letter-spacing:.07em; color:var(--muted); }}
  /* RTL polish for the Persian panel */
  [dir="rtl"] .kpi::before {{ left:auto; right:0; }}
  [dir="rtl"] .mono, [dir="rtl"] .num {{ direction:ltr; }}
  [dir="rtl"] ul {{ padding-left:0; padding-right:20px; }}
</style>
</head>
<body>

<div class="appbar">
  <div class="brand">
    <div class="logo">{logo_text}</div>
    <div>
      <h1>{escape(s['h1'].format(asset=ctx['asset']))}</h1>
      <div class="subtitle">{escape(s['subtitle'].format(
          as_of=snap['as_of'], generated=ctx['generated'],
          sources=', '.join(ctx['sources'])))}</div>
    </div>
  </div>
</div>

<div class="kpi-strip">{kpi_html}</div>

<nav class="section-nav" aria-label="{escape(s['nav_label'])}">{nav_html}</nav>

<main class="page">

<h2 id="overview">{escape(s['sec_overview'])}</h2>
<div class="grid cols2">
  <div class="card">
    <div class="ov-item"><span class="muted">{escape(s['ov_macro_relevance'])}</span><b>{escape(rel_display)}</b></div>
    <h3 style="margin-top:14px">{escape(s['ov_risks'])}</h3>{risks_html}
  </div>
  <div class="card">
    <h3>{escape(s['ov_top_bull'])}</h3>{bull_html}
    <h3 style="margin-top:14px">{escape(s['ov_top_bear'])}</h3>{bear_html}
  </div>
</div>

<h2 id="evidence">{escape(s['sec_evidence'])}</h2>
<div class="grid facts">{fact_cards}</div>

<h2 id="narrative">{escape(s['sec_narrative'])}</h2>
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

<h2 id="scenarios">{escape(s['sec_scenarios'])}</h2>
{scenarios_html}

<h2 id="events">{escape(s['sec_events'])}</h2>
{events_html}

<h2 id="changed">{escape(s['h_changed'])}</h2>
<div class="card">
  {state_cmp}
  {changes_html}
</div>

<h2 id="evolution">{escape(s['sec_evolution'])}</h2>
{evolution_html}

<h2 id="overlay">{escape(s['sec_overlay'])}</h2>
{overlay_html}

<h2 id="charts">{escape(s['sec_charts'])}</h2>
<div class="grid charts">{chart_divs}</div>

<details id="status" class="section">
<summary>{escape(s['sec_status'])}</summary>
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
</details>

<details id="quality" class="section">
<summary>{escape(s['sec_quality'])}</summary>
<div class="card">
  <table>
    <tr><th>{escape(s['th_when'])}</th><th>{escape(s['th_series'])}</th>
        <th>{escape(s['th_type'])}</th><th>{escape(s['th_detail'])}</th></tr>
    {issue_rows}
  </table>
</div>
</details>

<details id="capabilities" class="section">
<summary>{escape(s['sec_capabilities'])}</summary>
<div class="grid caps">{cap_cards}</div>
</details>

<footer>
  {escape(s['footer'])}
</footer>
</main>

<script>
const CHARTS = {json.dumps(chart_configs)};
const OVERLAY = {json.dumps(overlay_payload)};
const OVERLAY_Y = {json.dumps(s['overlay_y'])};
const OVERLAY_HINTS = {json.dumps(overlay_hints)};
const OVERLAY_HINT_FMT = {json.dumps(overlay_hint_fmt)};
const OVERLAY_DEFAULT = {json.dumps(default_preset)};
Chart.defaults.color = "#8b97ae";
Chart.defaults.borderColor = "#212b3e";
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

// --- Interactive overlay chart (presets + custom) ---------------------------
(function () {{
  const canvas = document.getElementById("chart_overlay");
  if (!canvas || !OVERLAY.series || !OVERLAY.series.length) return;
  const byId = Object.fromEntries(OVERLAY.series.map(s => [s.id, s]));
  const emptyMsg = document.getElementById("ov-empty");
  const hintEl = document.getElementById("ov-hint");
  const customPanel = document.getElementById("ov-custom");
  const presetById = Object.fromEntries((OVERLAY.presets || []).map(p => [p.id, p]));
  let mode = "preset";
  let activePreset = OVERLAY_DEFAULT;

  const chart = new Chart(canvas, {{
    type: "line",
    data: {{ labels: OVERLAY.labels, datasets: [] }},
    options: {{
      animation: false, responsive: true, maintainAspectRatio: true, aspectRatio: 2.4,
      interaction: {{ mode: "nearest", intersect: false }},
      plugins: {{
        legend: {{ display: true, labels: {{ boxWidth: 10 }} }},
        tooltip: {{
          callbacks: {{
            label: function (ctx) {{
              const ser = byId[ctx.dataset.seriesId];
              if (!ser) return ctx.formattedValue;
              const raw = ser.raw[ctx.dataIndex];
              if (raw === null || raw === undefined) return ser.title + ": —";
              return ser.title + ": " + raw + " " + ser.unit
                   + "  (norm " + ctx.formattedValue + ")";
            }},
          }},
        }},
      }},
      scales: {{
        x: {{ ticks: {{ maxTicksLimit: 10, maxRotation: 0 }}, grid: {{ display: false }} }},
        y: {{ min: 0, max: 100, title: {{ display: true, text: OVERLAY_Y }},
             ticks: {{ maxTicksLimit: 6 }} }},
      }},
    }},
  }});

  function setChecks(ids) {{
    const want = new Set(ids);
    document.querySelectorAll("input[data-overlay-id]").forEach(el => {{
      el.checked = want.has(el.getAttribute("data-overlay-id"));
    }});
  }}

  function selectedIds() {{
    return Array.from(document.querySelectorAll("input[data-overlay-id]:checked"))
                .map(el => el.getAttribute("data-overlay-id"))
                .filter(id => byId[id]);
  }}

  function rebuild() {{
    const ids = selectedIds();
    chart.data.datasets = ids.map(id => {{
      const ser = byId[id];
      return {{
        label: ser.title,
        seriesId: ser.id,
        data: ser.norm,
        borderColor: ser.color,
        backgroundColor: "transparent",
        borderWidth: 1.8, pointRadius: 0, spanGaps: true, tension: 0.1,
      }};
    }});
    chart.update("none");
    if (emptyMsg) emptyMsg.style.display = ids.length ? "none" : "block";
    canvas.style.display = ids.length ? "block" : "none";
  }}

  function setActiveButton(presetId) {{
    document.querySelectorAll(".ov-preset").forEach(btn => {{
      btn.classList.toggle("active", btn.getAttribute("data-preset") === presetId);
    }});
  }}

  function applyPreset(presetId) {{
    activePreset = presetId;
    setActiveButton(presetId);
    if (presetId === "custom") {{
      mode = "custom";
      if (customPanel) customPanel.hidden = false;
      if (hintEl) hintEl.textContent = "";
      rebuild();
      return;
    }}
    mode = "preset";
    if (customPanel) customPanel.hidden = true;
    const preset = presetById[presetId];
    if (!preset) return;
    setChecks(preset.series);
    if (hintEl) {{
      const tip = OVERLAY_HINTS[presetId] || "";
      hintEl.textContent = tip ? OVERLAY_HINT_FMT.replace("{{hint}}", tip) : "";
    }}
    rebuild();
  }}

  document.querySelectorAll(".ov-preset").forEach(btn => {{
    btn.addEventListener("click", () => applyPreset(btn.getAttribute("data-preset")));
  }});
  document.querySelectorAll("input[data-overlay-id]").forEach(el => {{
    el.addEventListener("change", () => {{
      if (mode !== "custom") applyPreset("custom");
      else rebuild();
    }});
  }});
  const allBtn = document.getElementById("ov-all");
  const clearBtn = document.getElementById("ov-clear");
  if (allBtn) allBtn.addEventListener("click", () => {{
    applyPreset("custom");
    document.querySelectorAll("input[data-overlay-id]").forEach(el => {{ el.checked = true; }});
    rebuild();
  }});
  if (clearBtn) clearBtn.addEventListener("click", () => {{
    applyPreset("custom");
    document.querySelectorAll("input[data-overlay-id]").forEach(el => {{ el.checked = false; }});
    rebuild();
  }});

  applyPreset(OVERLAY_DEFAULT);
}})();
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
