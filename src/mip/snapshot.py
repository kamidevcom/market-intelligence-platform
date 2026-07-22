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
from .config import ASSET, SERIES_BY_ID
from .quality import QualityReport

TRADING_DAYS = 252


def _percentile_of_last(series: pd.Series, window: int) -> float | None:
    tail = series.tail(window).dropna()
    if len(tail) < max(20, window // 4):
        return None
    return float((tail <= tail.iloc[-1]).mean() * 100)


def _fact(fact_id: str, label: str, series_id: str, frame: pd.Series,
          value: float, direction: str, detail: str,
          percentile: float | None = None, stale: bool = False) -> dict[str, Any]:
    return {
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

    # --- Fundamentals: inventories -------------------------------------------
    def stock_fact(fact_id: str, label: str, series_id: str,
                   missing_label: str | None = None) -> None:
        """Weekly stock series: latest draw/build + 4-week trend (kbbl -> Mbbl)."""
        stocks = frame(series_id)
        if len(stocks) < 5:
            if missing_label:
                missing.append(missing_label)
            return
        delta1 = float(stocks.iloc[-1] - stocks.iloc[-2]) / 1000
        delta4 = float(stocks.iloc[-1] - stocks.iloc[-5]) / 1000
        direction = "down" if delta1 < 0 else ("up" if delta1 > 0 else "flat")
        word = "draw" if delta1 < 0 else "build"
        trend4 = "drawing" if delta4 < 0 else "building"
        facts.append(_fact(
            fact_id, label, series_id, stocks, delta1, direction,
            f"{label}: weekly {word} of {abs(delta1):.1f} Mbbl "
            f"(4-week: {trend4} {abs(delta4):.1f} Mbbl; week ending {stocks.index[-1].date()})",
            stale=series_id in stale,
        ))

    stock_fact("inventories", "US commercial crude inventories",
               "wti.inventory.us_commercial",
               "US crude inventories (EIA data not available)")
    stock_fact("cushing", "Cushing crude stocks (WTI delivery point)",
               "wti.inventory.cushing")
    stock_fact("spr", "Strategic Petroleum Reserve", "wti.inventory.spr")

    # Product stocks: gasoline + distillate combined (demand proxy).
    gasoline = frame("wti.inventory.gasoline")
    distillate = frame("wti.inventory.distillate")
    if len(gasoline) >= 5 and len(distillate) >= 5:
        common = gasoline.index.intersection(distillate.index)
        products = (gasoline[common] + distillate[common]).sort_index()
        if len(products) >= 5:
            delta4 = float(products.iloc[-1] - products.iloc[-5]) / 1000
            direction = "down" if delta4 < 0 else ("up" if delta4 > 0 else "flat")
            trend = "drawing" if delta4 < 0 else "building"
            facts.append(_fact(
                "product_stocks", "Refined product stocks (gasoline + distillate)",
                "wti.inventory.gasoline", products, delta4, direction,
                f"Refined products (gasoline + distillate) {trend} {abs(delta4):.1f} Mbbl "
                f"over 4 weeks (week ending {products.index[-1].date()}); "
                f"draws imply firm end-user demand",
                stale=("wti.inventory.gasoline" in stale or "wti.inventory.distillate" in stale),
            ))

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
