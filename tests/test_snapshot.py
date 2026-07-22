"""Snapshot-level tests: derived facts from stored observations (no network)."""

from datetime import date, timedelta

import pytest

from mip import db
from mip.config import SERIES
from mip.quality import QualityReport
from mip.snapshot import build_snapshot

TODAY = date(2026, 7, 22)


@pytest.fixture()
def conn(tmp_path):
    conn = db.connect(tmp_path / "test.db")
    db.init_db(conn)
    db.register_series(conn, SERIES)
    yield conn
    conn.close()


def empty_quality() -> QualityReport:
    return QualityReport(stale=[], issues=[], fresh_categories=set())


def insert_daily(conn, series_id, values, end=TODAY):
    obs = []
    for i, value in enumerate(reversed(values)):
        ts = end - timedelta(days=i)
        obs.append((series_id, ts.isoformat(), float(value)))
    db.insert_observations(conn, obs)


def insert_weekly(conn, series_id, values, end=TODAY):
    obs = []
    for i, value in enumerate(reversed(values)):
        ts = end - timedelta(weeks=i)
        obs.append((series_id, ts.isoformat(), float(value)))
    db.insert_observations(conn, obs)


def get_fact(snapshot, fact_id):
    return next((f for f in snapshot["facts"] if f["id"] == fact_id), None)


def test_market_structure_fact_backwardation(conn):
    insert_daily(conn, "wti.price.close", [80.0 + 0.1 * i for i in range(40)])
    insert_daily(conn, "wti.price.m2_close", [78.0 + 0.1 * i for i in range(40)])
    snap = build_snapshot(conn, empty_quality(), today=TODAY)
    fact = get_fact(snap, "market_structure")
    assert fact is not None
    assert fact["direction"] == "up"                # backwardation = bullish signal
    assert fact["value"] == pytest.approx(2.0)      # M1 - M2
    assert "backwardation" in fact["detail"]


def test_market_structure_missing_without_m2(conn):
    insert_daily(conn, "wti.price.close", [80.0] * 40)
    snap = build_snapshot(conn, empty_quality(), today=TODAY)
    assert get_fact(snap, "market_structure") is None
    assert any("market structure" in m for m in snap["missing"])


def test_inventory_fact_uses_seasonal_deviation(conn):
    # 6 years of weekly stocks at a constant 400,000 kbbl, latest week 10% below.
    values = [400_000.0] * (6 * 52)
    values[-1] = 360_000.0
    insert_weekly(conn, "wti.inventory.us_commercial", values)
    snap = build_snapshot(conn, empty_quality(), today=TODAY)
    fact = get_fact(snap, "inventories")
    assert fact["direction"] == "down"              # below seasonal norm
    assert fact["seasonal"]["deviation_pct"] == pytest.approx(-10.0, abs=0.5)
    assert "below the 5-year seasonal average" in fact["detail"]


def test_inventory_fact_falls_back_to_flows_without_history(conn):
    # Only 10 weeks of history: seasonal comparison impossible.
    insert_weekly(conn, "wti.inventory.us_commercial",
                  [400_000.0] * 9 + [398_000.0])
    snap = build_snapshot(conn, empty_quality(), today=TODAY)
    fact = get_fact(snap, "inventories")
    assert fact is not None
    assert "seasonal comparison unavailable" in fact["detail"]
    assert fact["direction"] == "down"              # weekly draw

def test_spr_stays_non_seasonal(conn):
    values = [600_000.0] * (6 * 52)
    values[-1] = 597_000.0
    insert_weekly(conn, "wti.inventory.spr", values)
    snap = build_snapshot(conn, empty_quality(), today=TODAY)
    fact = get_fact(snap, "spr")
    assert "seasonal" not in fact
    assert "policy-driven" in fact["detail"]
