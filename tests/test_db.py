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
