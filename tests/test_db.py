"""Revision-tracking behavior of the storage layer (data-architecture.md §3)."""

import sqlite3

import pytest

from mip import db
from mip.config import SERIES


@pytest.fixture()
def conn(tmp_path):
    conn = db.connect(tmp_path / "test.db")
    db.init_db(conn)
    db.register_series(conn, SERIES)
    yield conn
    conn.close()


def test_new_revised_unchanged_counts(conn):
    sid = "wti.price.close"
    counts = db.insert_observations(conn, [(sid, "2026-07-20", 80.0)])
    assert counts == {"new": 1, "revised": 0, "unchanged": 0}

    counts = db.insert_observations(conn, [(sid, "2026-07-20", 80.0)])
    assert counts == {"new": 0, "revised": 0, "unchanged": 1}

    counts = db.insert_observations(conn, [(sid, "2026-07-20", 81.5)])
    assert counts == {"new": 0, "revised": 1, "unchanged": 0}


def test_revision_preserved_and_current_value_is_latest(conn):
    sid = "wti.inventory.us_commercial"
    db.insert_observations(conn, [(sid, "2026-07-11", 420000.0)])
    db.insert_observations(conn, [(sid, "2026-07-11", 421500.0)])  # provider revision

    rows = conn.execute(
        "SELECT value, is_revision FROM observations WHERE series_id=? ORDER BY ingested_at, is_revision",
        (sid,),
    ).fetchall()
    assert len(rows) == 2  # original never overwritten

    frame = db.series_frame(conn, sid)
    assert float(frame.iloc[-1]) == 421500.0  # current view returns the revision


def test_series_frame_sorted_by_date(conn):
    sid = "wti.price.close"
    db.insert_observations(conn, [
        (sid, "2026-07-21", 81.0),
        (sid, "2026-07-18", 79.0),
        (sid, "2026-07-20", 80.0),
    ])
    frame = db.series_frame(conn, sid)
    assert list(frame.values) == [79.0, 80.0, 81.0]


def test_migration_is_idempotent(tmp_path):
    """init_db can run repeatedly, including on a pre-assessment_json database."""
    path = tmp_path / "old.db"
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    # Old-shape snapshots table (before the assessment_json column existed).
    conn.execute("CREATE TABLE snapshots (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                 "created_at TEXT NOT NULL, asset TEXT NOT NULL, "
                 "facts_json TEXT NOT NULL)")
    conn.execute("INSERT INTO snapshots (created_at, asset, facts_json) "
                 "VALUES ('2026-07-01T00:00:00Z', 'WTI', '{}')")
    conn.commit()

    db.init_db(conn)  # migrates
    db.init_db(conn)  # and is safe to run again
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(snapshots)")}
    assert "assessment_json" in cols
    # Pre-migration rows survive and read back with a null assessment.
    rows = db.recent_snapshots(conn, "WTI", n=5)
    assert rows[0]["assessment"] is None
    conn.close()


def test_snapshot_assessment_round_trip_and_history(conn):
    facts = {"facts": [], "as_of": "2026-07-22"}
    db.save_snapshot(conn, "WTI", facts)  # no assessment (e.g. legacy caller)
    db.save_snapshot(conn, "WTI", facts, {"bias": "bullish", "confidence": "Medium"})
    db.save_snapshot(conn, "WTI", facts, {"bias": "neutral / mixed", "confidence": "Low"})

    latest = db.recent_snapshots(conn, "WTI", n=1)[0]
    assert latest["assessment"]["bias"] == "neutral / mixed"

    # History: one row per day (latest wins), assessment-less snapshots excluded.
    history = db.snapshot_history(conn, "WTI")
    assert len(history) == 1
    assert history[0]["assessment"]["bias"] == "neutral / mixed"
