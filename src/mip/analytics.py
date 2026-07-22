"""Pure analytical math: seasonal context and futures market structure.

Functions here take pandas Series in and return plain dicts out - no database,
no I/O - so the analytical core is unit-testable in isolation and reusable for
any asset (ADR-0003).
"""

from __future__ import annotations

from typing import Any

import pandas as pd

# A seasonal comparison needs at least this many prior years to be meaningful.
MIN_SEASONAL_YEARS = 3
# Observations within +/- this many days of the anchor day-of-year count as
# "the same time of year" (weekly data -> one or two rows per year).
SEASONAL_WINDOW_DAYS = 10


def _same_season_values(series: pd.Series, anchor: pd.Timestamp,
                        years: int) -> dict[int, float]:
    """{year: value closest to the anchor's day-of-year} for prior years."""
    out: dict[int, float] = {}
    for back in range(1, years + 1):
        year = anchor.year - back
        try:
            target = anchor.replace(year=year)
        except ValueError:  # Feb 29
            target = anchor.replace(year=year, day=28)
        window = series[(series.index >= target - pd.Timedelta(days=SEASONAL_WINDOW_DAYS))
                        & (series.index <= target + pd.Timedelta(days=SEASONAL_WINDOW_DAYS))]
        if window.empty:
            continue
        nearest = (window.index - target).map(abs).argmin()
        out[year] = float(window.iloc[nearest])
    return out


def seasonal_context(series: pd.Series, years: int = 5) -> dict[str, Any] | None:
    """Compare the latest observation with the same time of year in prior years.

    Returns None when fewer than MIN_SEASONAL_YEARS prior years are available.

    Keys:
        mean / min / max     seasonal statistics across prior years
        deviation_pct        (last - mean) / mean * 100
        deviation_abs        last - mean (series units)
        range_position       0..100, where the last value sits in the seasonal
                             min..max range (can exceed the bounds)
        years_used           number of prior years found
        typical_delta1       average week-over-week change at this time of year
                             (None when prior-week data is unavailable)
    """
    series = series.dropna().sort_index()
    if series.empty:
        return None
    anchor = series.index[-1]
    last = float(series.iloc[-1])

    values = _same_season_values(series, anchor, years)
    if len(values) < MIN_SEASONAL_YEARS:
        return None

    vals = list(values.values())
    mean = sum(vals) / len(vals)
    lo, hi = min(vals), max(vals)
    range_position = 50.0 if hi == lo else (last - lo) / (hi - lo) * 100

    # Typical week-over-week change at this time of year, from the same years.
    prev_week = _same_season_values(
        series, anchor - pd.Timedelta(days=7), years)
    deltas = [values[y] - prev_week[y] for y in values if y in prev_week]
    typical_delta1 = sum(deltas) / len(deltas) if deltas else None

    return {
        "mean": mean,
        "min": lo,
        "max": hi,
        "deviation_pct": (last - mean) / mean * 100 if mean else 0.0,
        "deviation_abs": last - mean,
        "range_position": range_position,
        "years_used": len(values),
        "typical_delta1": typical_delta1,
    }


def seasonal_band(series: pd.Series, years: int = 5) -> pd.DataFrame | None:
    """Per-date seasonal min/mean/max over prior years, for charting.

    Returns a DataFrame indexed like the input's recent window with columns
    smin / smean / smax, or None when history is insufficient.
    """
    series = series.dropna().sort_index()
    if series.empty:
        return None
    rows = {}
    for ts in series.index:
        values = _same_season_values(series, ts, years)
        if len(values) < MIN_SEASONAL_YEARS:
            continue
        vals = list(values.values())
        rows[ts] = {"smin": min(vals), "smean": sum(vals) / len(vals), "smax": max(vals)}
    if not rows:
        return None
    return pd.DataFrame.from_dict(rows, orient="index").sort_index()


def calendar_spread(m1: pd.Series, m2: pd.Series,
                    trend_days: int = 20) -> dict[str, Any] | None:
    """Front-month minus second-month spread and its recent trend.

    Positive spread = backwardation (prompt barrels command a premium: tight
    physical market). Negative = contango (oversupply / storage economics).
    """
    m1, m2 = m1.dropna(), m2.dropna()
    common = m1.index.intersection(m2.index)
    if len(common) < 3:
        return None
    spread = (m1[common] - m2[common]).sort_index()
    last = float(spread.iloc[-1])
    prior_idx = -min(trend_days, len(spread) - 1) - 1
    prior = float(spread.iloc[prior_idx])
    history_pct = float((spread <= last).mean() * 100) if len(spread) >= 20 else None
    return {
        "spread": last,
        "spread_prior": prior,
        "trend": "widening" if last > prior else ("narrowing" if last < prior else "flat"),
        "structure": "backwardation" if last > 0 else ("contango" if last < 0 else "flat"),
        "as_of": spread.index[-1],
        "n_obs": len(spread),
        "history_pct": history_pct,
    }
