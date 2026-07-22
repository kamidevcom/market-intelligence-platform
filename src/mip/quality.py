"""Data quality checks (data-architecture.md §6).

Findings are recorded in quality_issues and returned so the narrative can
surface them: a check failure is visible data, never a silent log line.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime

import pandas as pd

from . import db
from .config import SERIES

PRICE_DIVERGENCE_PCT = 8.0   # futures front-month vs spot sanity bound
DAILY_JUMP_PCT = 20.0        # |daily move| beyond this is quarantined for review


@dataclass
class QualityReport:
    stale: list[str]                 # series_ids beyond staleness bound
    issues: list[str]                # human-readable findings this run
    fresh_categories: set[str]       # categories with at least one fresh series


def run_checks(conn: sqlite3.Connection, today: date | None = None) -> QualityReport:
    today = today or date.today()
    stale: list[str] = []
    issues: list[str] = []
    fresh_categories: set[str] = set()

    frames: dict[str, pd.Series] = {}
    for s in SERIES:
        frames[s.series_id] = db.series_frame(conn, s.series_id)

    # 1. Freshness
    for s in SERIES:
        frame = frames[s.series_id]
        if frame.empty:
            # Missing entirely: surfaced via snapshot's "missing" list, not as stale.
            msg = f"{s.series_id}: no data ingested"
            issues.append(msg)
            db.record_issue(conn, s.series_id, "missing_source", msg)
            continue
        age = (today - frame.index[-1].date()).days
        if age > s.max_staleness_days:
            stale.append(s.series_id)
            msg = f"{s.series_id}: last observation {frame.index[-1].date()} ({age}d old, bound {s.max_staleness_days}d)"
            issues.append(msg)
            db.record_issue(conn, s.series_id, "stale", msg)
        else:
            fresh_categories.add(s.category)

    # 2. Cross-source sanity: futures close vs FRED spot on last common date
    fut, spot = frames.get("wti.price.close"), frames.get("wti.price.spot")
    if fut is not None and spot is not None and not fut.empty and not spot.empty:
        common = fut.index.intersection(spot.index)
        if len(common):
            ts = common[-1]
            divergence = abs(fut[ts] - spot[ts]) / spot[ts] * 100
            if divergence > PRICE_DIVERGENCE_PCT:
                msg = (f"futures close {fut[ts]:.2f} vs spot {spot[ts]:.2f} on "
                       f"{ts.date()}: {divergence:.1f}% divergence (bound {PRICE_DIVERGENCE_PCT}%)")
                issues.append(msg)
                db.record_issue(conn, "wti.price.close", "divergence", msg)

    # 3. Jump check on the price series
    if fut is not None and len(fut) > 1:
        pct = fut.pct_change().dropna() * 100
        jumps = pct[pct.abs() > DAILY_JUMP_PCT].tail(5)
        for ts, move in jumps.items():
            msg = f"wti.price.close: {move:+.1f}% daily move on {ts.date()}"
            issues.append(msg)
            db.record_issue(conn, "wti.price.close", "jump", msg)

    return QualityReport(stale=stale, issues=issues, fresh_categories=fresh_categories)
