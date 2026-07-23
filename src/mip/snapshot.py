"""Market state snapshot: derived, explainable facts from stored observations.

Every fact carries its value, direction, context (percentile / change), the
series it came from, and its as-of date - so every narrative claim is
traceable to data (ADR-0004). The narrative generator consumes only snapshots.
"""

from __future__ import annotations

import sqlite3
from datetime import date
from typing import Any

import pandas as pd

from . import db
from .analytics import calendar_spread, seasonal_context
from .config import ASSET, SERIES_BY_ID
from .quality import QualityReport

TRADING_DAYS = 252

# Seasonal deviation (%) beyond which a stock level counts as directional.
SEASONAL_DEVIATION_THRESHOLD = 2.0


def _percentile_of_last(series: pd.Series, window: int) -> float | None:
    tail = series.tail(window).dropna()
    if len(tail) < max(20, window // 4):
        return None
    return float((tail <= tail.iloc[-1]).mean() * 100)


def _fact(fact_id: str, label: str, series_id: str, frame: pd.Series,
          value: float, direction: str, detail: str,
          percentile: float | None = None, stale: bool = False,
          seasonal: dict[str, Any] | None = None) -> dict[str, Any]:
    fact = {
        "id": fact_id,
        "label": label,
        "series_id": series_id,
        "as_of": frame.index[-1].date().isoformat() if not frame.empty else None,
        "value": round(value, 4),
        "direction": direction,   # up | down | flat
        "percentile": round(percentile, 1) if percentile is not None else None,
        "detail": detail,
        "stale": stale,
    }
    if seasonal is not None:
        fact["seasonal"] = {
            "deviation_pct": round(seasonal["deviation_pct"], 2),
            "range_position": round(seasonal["range_position"], 1),
            "years_used": seasonal["years_used"],
        }
    return fact


def build_snapshot(conn: sqlite3.Connection, quality: QualityReport,
                   today: date | None = None) -> dict[str, Any]:
    today = today or date.today()
    stale = set(quality.stale)
    facts: list[dict[str, Any]] = []
    missing: list[str] = []

    def frame(series_id: str) -> pd.Series:
        return db.series_frame(conn, series_id)

    # --- Price trend -------------------------------------------------------
    close = frame("wti.price.close")
    if len(close) >= 60:
        last = float(close.iloc[-1])
        ma20 = float(close.rolling(20).mean().iloc[-1])
        ma50 = float(close.rolling(50).mean().iloc[-1])
        ret20 = (last / float(close.iloc[-21]) - 1) * 100
        if last > ma20 > ma50:
            direction, desc = "up", "above rising short- and medium-term averages"
        elif last < ma20 < ma50:
            direction, desc = "down", "below falling short- and medium-term averages"
        else:
            direction, desc = "flat", "between short- and medium-term averages (transitioning)"
        facts.append(_fact(
            "price_trend", "Price trend", "wti.price.close", close, last, direction,
            f"WTI front-month {last:.2f} USD/bbl, {desc}; "
            f"20-day return {ret20:+.1f}% (20d MA {ma20:.2f}, 50d MA {ma50:.2f})",
            stale="wti.price.close" in stale,
        ))
    else:
        missing.append("price trend (insufficient price history)")

    # --- Volatility ---------------------------------------------------------
    if len(close) >= 60:
        rets = close.pct_change().dropna()
        rv = rets.rolling(20).std() * (TRADING_DAYS ** 0.5) * 100
        rv = rv.dropna()
        if not rv.empty:
            pct = _percentile_of_last(rv, 2 * TRADING_DAYS)
            last_rv = float(rv.iloc[-1])
            direction = "up" if pct is not None and pct >= 70 else ("down" if pct is not None and pct <= 30 else "flat")
            facts.append(_fact(
                "realized_vol", "Realized volatility", "wti.price.close", close,
                last_rv, direction,
                f"20-day realized volatility {last_rv:.1f}% annualized"
                + (f" ({pct:.0f}th percentile of 2y)" if pct is not None else ""),
                percentile=pct, stale="wti.price.close" in stale,
            ))

    ovx = frame("wti.vol.ovx")
    if not ovx.empty:
        pct = _percentile_of_last(ovx, 2 * TRADING_DAYS)
        last_ovx = float(ovx.iloc[-1])
        direction = "up" if pct is not None and pct >= 70 else ("down" if pct is not None and pct <= 30 else "flat")
        facts.append(_fact(
            "implied_vol", "Implied volatility (OVX)", "wti.vol.ovx", ovx,
            last_ovx, direction,
            f"OVX {last_ovx:.1f}" + (f" ({pct:.0f}th percentile of 2y)" if pct is not None else ""),
            percentile=pct, stale="wti.vol.ovx" in stale,
        ))
    else:
        missing.append("implied volatility (OVX)")

    # --- Market structure (contango / backwardation) --------------------------
    m2 = frame("wti.price.m2_close")
    structure = calendar_spread(close, m2) if not m2.empty else None
    if structure is not None:
        direction = ("up" if structure["structure"] == "backwardation"
                     else ("down" if structure["structure"] == "contango" else "flat"))
        detail = (
            f"M1-M2 spread {structure['spread']:+.2f} USD/bbl ({structure['structure']}), "
            f"{structure['trend']} over ~20 sessions "
            f"(as of {structure['as_of'].date()}, {structure['n_obs']} overlapping sessions)"
        )
        if structure["history_pct"] is not None:
            detail += f"; spread at the {structure['history_pct']:.0f}th percentile of stored history"
        detail += ("; backwardation signals a tight prompt market"
                   if structure["structure"] == "backwardation"
                   else "; contango signals comfortable prompt supply"
                   if structure["structure"] == "contango" else "")
        # Secondary input: spot-vs-futures basis where dates overlap.
        spot = frame("wti.price.spot")
        overlap = spot.index.intersection(close.index)
        if len(overlap) >= 1:
            basis = float(spot[overlap].iloc[-1] - close[overlap].iloc[-1])
            detail += f"; spot-futures basis {basis:+.2f} USD/bbl on {overlap[-1].date()}"
        facts.append(_fact(
            "market_structure", "Futures market structure", "wti.price.m2_close",
            m2, structure["spread"], direction, detail,
            percentile=structure["history_pct"],
            stale=("wti.price.m2_close" in stale or "wti.price.close" in stale),
        ))
    else:
        missing.append("futures market structure (M2 contract data not yet accumulated)")

    # --- Fundamentals: inventories -------------------------------------------
    def _seasonal_stock_fact(fact_id: str, label: str, series_id: str,
                             stocks: pd.Series, is_stale: bool) -> None:
        """Stock fact where direction comes from the seasonal deviation, not
        the raw weekly delta. Weekly flow stays in the detail for context."""
        delta1 = float(stocks.iloc[-1] - stocks.iloc[-2]) / 1000
        word = "draw" if delta1 < 0 else "build"
        week_ending = stocks.index[-1].date()

        ctx = seasonal_context(stocks, years=5)
        if ctx is None:
            # Not enough history for a seasonal comparison - fall back to flows.
            delta4 = float(stocks.iloc[-1] - stocks.iloc[-5]) / 1000
            direction = "down" if delta1 < 0 else ("up" if delta1 > 0 else "flat")
            trend4 = "drawing" if delta4 < 0 else "building"
            facts.append(_fact(
                fact_id, label, series_id, stocks, delta1, direction,
                f"{label}: weekly {word} of {abs(delta1):.1f} Mbbl "
                f"(4-week: {trend4} {abs(delta4):.1f} Mbbl; week ending {week_ending}); "
                f"seasonal comparison unavailable (insufficient history)",
                stale=is_stale,
            ))
            return

        dev = ctx["deviation_pct"]
        if dev <= -SEASONAL_DEVIATION_THRESHOLD:
            direction, rel = "down", "below"
        elif dev >= SEASONAL_DEVIATION_THRESHOLD:
            direction, rel = "up", "above"
        else:
            direction = "flat"
            rel = "below" if dev < 0 else "above"

        typical = ctx["typical_delta1"]
        flow = f"weekly {word} {abs(delta1):.1f} Mbbl"
        if typical is not None:
            typ_word = "draw" if typical < 0 else "build"
            flow += f" vs typical {typ_word} {abs(typical) / 1000:.1f} for this week of the year"
        facts.append(_fact(
            fact_id, label, series_id, stocks, dev, direction,
            f"{label} {abs(dev):.1f}% {rel} the {ctx['years_used']}-year seasonal average "
            f"({ctx['range_position']:.0f}% of seasonal range); {flow} "
            f"(week ending {week_ending})",
            stale=is_stale, seasonal=ctx,
        ))

    def stock_fact(fact_id: str, label: str, series_id: str,
                   missing_label: str | None = None) -> None:
        stocks = frame(series_id)
        if len(stocks) < 5:
            if missing_label:
                missing.append(missing_label)
            return
        _seasonal_stock_fact(fact_id, label, series_id, stocks, series_id in stale)

    stock_fact("inventories", "US commercial crude inventories",
               "wti.inventory.us_commercial",
               "US crude inventories (EIA data not available)")
    stock_fact("cushing", "Cushing crude stocks (WTI delivery point)",
               "wti.inventory.cushing")

    # SPR is policy-driven: no seasonal normalization, context-only (plan §1).
    spr = frame("wti.inventory.spr")
    if len(spr) >= 5:
        delta1 = float(spr.iloc[-1] - spr.iloc[-2]) / 1000
        delta4 = float(spr.iloc[-1] - spr.iloc[-5]) / 1000
        direction = "down" if delta1 < 0 else ("up" if delta1 > 0 else "flat")
        word = "draw" if delta1 < 0 else "build"
        trend4 = "drawing" if delta4 < 0 else "building"
        facts.append(_fact(
            "spr", "Strategic Petroleum Reserve", "wti.inventory.spr", spr,
            delta1, direction,
            f"Strategic Petroleum Reserve: weekly {word} of {abs(delta1):.1f} Mbbl "
            f"(4-week: {trend4} {abs(delta4):.1f} Mbbl; week ending {spr.index[-1].date()}); "
            f"policy-driven, not seasonally normalized",
            stale="wti.inventory.spr" in stale,
        ))

    # Product stocks: gasoline + distillate combined (demand proxy).
    gasoline = frame("wti.inventory.gasoline")
    distillate = frame("wti.inventory.distillate")
    if len(gasoline) >= 5 and len(distillate) >= 5:
        common = gasoline.index.intersection(distillate.index)
        products = (gasoline[common] + distillate[common]).sort_index()
        if len(products) >= 5:
            _seasonal_stock_fact(
                "product_stocks", "Refined product stocks (gasoline + distillate)",
                "wti.inventory.gasoline", products,
                ("wti.inventory.gasoline" in stale or "wti.inventory.distillate" in stale),
            )

    # --- Fundamentals: supply --------------------------------------------------
    production = frame("wti.supply.us_production")
    if len(production) >= 14:
        last_p = float(production.iloc[-1])
        prior_p = float(production.iloc[-14])  # ~13 weeks ago
        chg_pct = (last_p / prior_p - 1) * 100
        direction = "up" if chg_pct > 0.5 else ("down" if chg_pct < -0.5 else "flat")
        facts.append(_fact(
            "us_production", "US crude production", "wti.supply.us_production",
            production, last_p, direction,
            f"US production {last_p / 1000:.2f} Mbbl/d, {chg_pct:+.1f}% vs ~3 months ago",
            stale="wti.supply.us_production" in stale,
        ))

    opec = frame("wti.supply.opec_production")
    if len(opec) >= 4:
        last_o = float(opec.iloc[-1])
        prior_o = float(opec.iloc[-4])  # 3 months earlier
        chg_pct = (last_o / prior_o - 1) * 100
        direction = "up" if chg_pct > 0.5 else ("down" if chg_pct < -0.5 else "flat")
        facts.append(_fact(
            "opec_production", "OPEC crude production (EIA STEO)",
            "wti.supply.opec_production", opec, last_o, direction,
            f"OPEC production {last_o:.1f} Mbbl/d as of {opec.index[-1].strftime('%Y-%m')}, "
            f"{chg_pct:+.1f}% vs 3 months earlier",
            stale="wti.supply.opec_production" in stale,
        ))

    util = frame("wti.supply.refinery_util")
    if not util.empty:
        pct = _percentile_of_last(util, 104)  # 2y of weeks
        last_u = float(util.iloc[-1])
        direction = "up" if pct is not None and pct >= 70 else (
            "down" if pct is not None and pct <= 30 else "flat")
        facts.append(_fact(
            "refinery_util", "Refinery utilization", "wti.supply.refinery_util",
            util, last_u, direction,
            f"Refinery utilization {last_u:.1f}%"
            + (f" ({pct:.0f}th percentile of 2y)" if pct is not None else "")
            + "; high runs imply strong refiner demand for crude",
            percentile=pct, stale="wti.supply.refinery_util" in stale,
        ))

    # --- Fundamentals: trade flows (context) -----------------------------------
    imports = frame("wti.trade.imports")
    exports = frame("wti.trade.exports")
    if len(imports) >= 5 and len(exports) >= 5:
        common = imports.index.intersection(exports.index)
        net = (imports[common] - exports[common]).sort_index()
        if len(net) >= 5:
            avg4 = float(net.tail(4).mean())
            prev4 = float(net.tail(8).head(4).mean()) if len(net) >= 8 else avg4
            direction = "up" if avg4 > prev4 else ("down" if avg4 < prev4 else "flat")
            facts.append(_fact(
                "net_imports", "US net crude imports", "wti.trade.imports",
                net, avg4, direction,
                f"Net imports {avg4 / 1000:.2f} Mbbl/d (4-week avg, "
                f"prior 4-week {prev4 / 1000:.2f})",
                stale=("wti.trade.imports" in stale or "wti.trade.exports" in stale),
            ))

    # --- Macro ---------------------------------------------------------------
    usd = frame("macro.usd.broad")
    if len(usd) >= 21:
        chg = (float(usd.iloc[-1]) / float(usd.iloc[-21]) - 1) * 100
        direction = "up" if chg > 0.25 else ("down" if chg < -0.25 else "flat")
        facts.append(_fact(
            "dollar", "US dollar (broad index)", "macro.usd.broad", usd,
            float(usd.iloc[-1]), direction,
            f"Broad dollar index {'up' if chg > 0 else 'down'} {abs(chg):.1f}% over ~1 month",
            stale="macro.usd.broad" in stale,
        ))
    else:
        missing.append("US dollar index")

    rates = frame("macro.rates.fedfunds")
    if len(rates) >= 63:
        last_r, prev_r = float(rates.iloc[-1]), float(rates.iloc[-63])
        chg_bp = (last_r - prev_r) * 100
        direction = "up" if chg_bp > 5 else ("down" if chg_bp < -5 else "flat")
        facts.append(_fact(
            "rates", "Fed funds rate", "macro.rates.fedfunds", rates, last_r, direction,
            f"Effective fed funds {last_r:.2f}%, {chg_bp:+.0f}bp over ~3 months",
            stale="macro.rates.fedfunds" in stale,
        ))
    else:
        missing.append("interest rates")

    # --- Macro Phase 3: China demand + recession risk (ADR-0013) --------------
    pmi = frame("macro.china.pmi")
    if len(pmi) >= 2:
        last_pmi = float(pmi.iloc[-1])
        prev_pmi = float(pmi.iloc[-2])
        # Direction vs expansion threshold 50, with MoM confirmation.
        if last_pmi >= 50 and last_pmi >= prev_pmi:
            direction = "up"
        elif last_pmi < 50 and last_pmi <= prev_pmi:
            direction = "down"
        elif last_pmi >= 50:
            direction = "up"
        elif last_pmi < 50:
            direction = "down"
        else:
            direction = "flat"
        regime = "expansion" if last_pmi >= 50 else "contraction"
        facts.append(_fact(
            "china_pmi", "China manufacturing PMI", "macro.china.pmi", pmi,
            last_pmi, direction,
            f"China manufacturing PMI {last_pmi:.1f} ({regime}), "
            f"{last_pmi - prev_pmi:+.1f} MoM as of {pmi.index[-1].strftime('%Y-%m')}",
            stale="macro.china.pmi" in stale,
        ))
    else:
        missing.append("China manufacturing PMI")

    china_imp = frame("macro.china.crude_imports")
    if len(china_imp) >= 2:
        last_ci = float(china_imp.iloc[-1])
        prev_ci = float(china_imp.iloc[-2])
        chg = (last_ci / prev_ci - 1) * 100 if prev_ci else 0.0
        yoy = None
        if len(china_imp) >= 13:
            yoy = (last_ci / float(china_imp.iloc[-13]) - 1) * 100
        direction = "up" if chg > 2 else ("down" if chg < -2 else "flat")
        detail = (f"China crude import value {last_ci:.1f} bln USD, "
                  f"{chg:+.1f}% MoM as of {china_imp.index[-1].strftime('%Y-%m')}")
        if yoy is not None:
            detail += f", {yoy:+.1f}% YoY"
        facts.append(_fact(
            "china_crude_imports", "China crude oil imports (customs value)",
            "macro.china.crude_imports", china_imp, last_ci, direction, detail,
            stale="macro.china.crude_imports" in stale,
        ))
    else:
        missing.append("China crude oil imports")

    curve = frame("macro.rates.t10y2y")
    if len(curve) >= 21:
        last_c = float(curve.iloc[-1])
        prev_c = float(curve.iloc[-21])
        chg = last_c - prev_c
        # Negative / falling spread = recession risk rising = bearish for oil.
        if last_c < 0:
            direction = "down"
        elif chg < -0.05:
            direction = "down"
        elif chg > 0.05:
            direction = "up"
        else:
            direction = "flat"
        shape = "inverted" if last_c < 0 else "upward-sloping"
        facts.append(_fact(
            "yield_curve", "US Treasury 10y-2y spread", "macro.rates.t10y2y",
            curve, last_c, direction,
            f"10y-2y spread {last_c:+.2f}pp ({shape}), "
            f"{chg:+.2f}pp over ~1 month",
            stale="macro.rates.t10y2y" in stale,
        ))

    nfci = frame("macro.financial.nfci")
    if len(nfci) >= 4:
        last_n = float(nfci.iloc[-1])
        prev_n = float(nfci.iloc[-4])
        # Higher NFCI = tighter financial conditions = bearish for risk/oil.
        direction = "up" if last_n > prev_n + 0.05 else (
            "down" if last_n < prev_n - 0.05 else "flat")
        tone = "tighter" if last_n > 0 else "looser than average"
        facts.append(_fact(
            "financial_conditions", "US financial conditions (NFCI)",
            "macro.financial.nfci", nfci, last_n, direction,
            f"NFCI {last_n:+.3f} ({tone}), "
            f"{last_n - prev_n:+.3f} over ~4 weeks",
            stale="macro.financial.nfci" in stale,
        ))

    unrate = frame("macro.labor.unrate")
    if len(unrate) >= 2:
        last_u = float(unrate.iloc[-1])
        prev_u = float(unrate.iloc[-2])
        chg = last_u - prev_u
        direction = "up" if chg > 0.05 else ("down" if chg < -0.05 else "flat")
        facts.append(_fact(
            "unemployment", "US unemployment rate", "macro.labor.unrate",
            unrate, last_u, direction,
            f"Unemployment rate {last_u:.1f}%, {chg:+.1f}pp MoM "
            f"as of {unrate.index[-1].strftime('%Y-%m')}",
            stale="macro.labor.unrate" in stale,
        ))

    # --- Positioning ----------------------------------------------------------
    mm = frame("wti.positioning.mm_net")
    if len(mm) >= 8:
        pct = _percentile_of_last(mm, 52)
        last_mm = float(mm.iloc[-1])
        chg4 = float(mm.iloc[-1] - mm.iloc[-5]) if len(mm) >= 5 else 0.0
        direction = "up" if chg4 > 0 else ("down" if chg4 < 0 else "flat")
        facts.append(_fact(
            "positioning", "Managed money net positioning",
            "wti.positioning.mm_net", mm, last_mm, direction,
            f"Managed money net {last_mm:+,.0f} contracts"
            + (f" ({pct:.0f}th percentile of 1y)" if pct is not None else "")
            + f", {chg4:+,.0f} over 4 weeks (as of {mm.index[-1].date()})",
            percentile=pct, stale="wti.positioning.mm_net" in stale,
        ))
    else:
        missing.append("managed money positioning (CFTC)")

    return {
        "asset": ASSET,
        "as_of": today.isoformat(),
        "facts": facts,
        "missing": missing,
        "stale_series": sorted(stale),
        "quality_issues": quality.issues,
    }
