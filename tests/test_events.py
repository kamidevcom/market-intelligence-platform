"""Curated event log (ADR-0014)."""

import pytest

from mip import db
from mip.config import SERIES
from mip.narrative import assess


@pytest.fixture()
def conn(tmp_path):
    conn = db.connect(tmp_path / "test.db")
    db.init_db(conn)
    db.register_series(conn, SERIES)
    yield conn
    conn.close()


def test_insert_list_resolve_event(conn):
    eid = db.insert_event(
        conn,
        event_date="2026-07-20",
        event_type="GEOPOLITICAL",
        asset="WTI",
        title="Strait of Hormuz disruption risk rises",
        summary="Shipping premiums widen after regional escalation.",
        polarity="bullish",
        importance="high",
    )
    assert eid >= 1
    active = db.list_events(conn, "WTI", status="active")
    assert len(active) == 1
    assert active[0]["title"].startswith("Strait")
    assert db.resolve_event(conn, eid) is True
    assert db.list_events(conn, "WTI", status="active") == []
    resolved = db.list_events(conn, "WTI", status="resolved")
    assert len(resolved) == 1
    assert resolved[0]["resolved_at"] is not None


def test_high_importance_event_caps_at_one_vote():
    snap = {
        "asset": "WTI",
        "as_of": "2026-07-23",
        "facts": [],
        "missing": ["price"],
        "stale_series": [],
        "quality_issues": [],
        "events": [
            {"event_date": "2026-07-20", "event_type": "GEOPOLITICAL",
             "title": "A", "summary": "", "polarity": "bullish",
             "importance": "high", "status": "active"},
            {"event_date": "2026-07-21", "event_type": "SUPPLY_SHOCK",
             "title": "B", "summary": "", "polarity": "bullish",
             "importance": "high", "status": "active"},
        ],
    }
    result = assess(snap)
    assert result["event_contribution"]["votes"] == 2
    assert result["event_contribution"]["contribution"] == 1  # capped
    assert any("high-importance curated event" in r
               for r in result["confidence_down"])


def test_medium_events_are_context_only():
    snap = {
        "asset": "WTI",
        "as_of": "2026-07-23",
        "facts": [],
        "missing": [],
        "stale_series": [],
        "quality_issues": [],
        "events": [
            {"event_date": "2026-07-20", "event_type": "POLICY",
             "title": "SPR chatter", "summary": "", "polarity": "bearish",
             "importance": "medium", "status": "active"},
        ],
    }
    result = assess(snap)
    assert result["event_contribution"]["contribution"] == 0
    assert any("curated event(s) on the board" in r for r in result["confidence_up"])
