"""Scenario engine and contradiction detection (ADR-0015)."""

from mip.narrative import assess
from mip.scenarios import build, render


def _fact(fid, direction, series_id, value=None, detail=None):
    f = {
        "id": fid,
        "label": fid.replace("_", " "),
        "detail": detail or f"{fid} is {direction}",
        "direction": direction,
        "series_id": series_id,
        "as_of": "2026-07-22",
    }
    if value is not None:
        f["value"] = value
    return f


def _snap(facts, events=None):
    return {
        "asset": "WTI",
        "as_of": "2026-07-23",
        "facts": facts,
        "missing": [],
        "stale_series": [],
        "quality_issues": [],
        "events": events or [],
    }


def test_alignment_follows_bias():
    snap = _snap([
        _fact("price_trend", "up", "wti.price.close"),
        _fact("market_structure", "up", "wti.price.m2_close"),
        _fact("positioning", "up", "wti.positioning.mm_net"),
    ])
    result = build(snap, assess(snap))
    by_id = {s["id"]: s for s in result["scenarios"]}
    assert set(by_id) == {"bullish", "bearish", "base"}
    assert by_id["bullish"]["alignment"] == "aligned"
    assert by_id["bearish"]["alignment"] == "contrary"
    assert by_id["base"]["alignment"] == "base"
    # Bullish evidence quotes the ranked drivers.
    assert by_id["bullish"]["evidence"]


def test_invalidation_only_references_present_facts():
    snap = _snap([
        _fact("market_structure", "up", "wti.price.m2_close"),
        _fact("positioning", "up", "wti.positioning.mm_net"),
    ])
    result = build(snap, assess(snap))
    bull = next(s for s in result["scenarios"] if s["id"] == "bullish")
    text = " ".join(bull["invalidation"])
    assert "contango" in text            # structure is monitored
    assert "net length" in text          # positioning is monitored
    assert "crude builds" not in text    # inventories not in snapshot


def test_contradictions_pairwise_and_price_vs_balance():
    snap = _snap([
        _fact("price_trend", "up", "wti.price.close"),
        _fact("market_structure", "down", "wti.price.m2_close"),
        _fact("inventories", "up", "wti.inventory.us_commercial"),
        _fact("us_production", "up", "wti.supply.us_production"),
    ])
    result = build(snap, assess(snap))
    descriptions = [c["description"] for c in result["contradictions"]]
    assert any("price trend is bullish while market structure is bearish" in d
               for d in descriptions)
    assert any("lacks fundamental confirmation" in d for d in descriptions)


def test_events_feed_matching_scenario_catalysts():
    events = [
        {"event_date": "2026-07-20", "event_type": "GEOPOLITICAL",
         "title": "Hormuz risk", "summary": "", "polarity": "bullish",
         "importance": "high", "status": "active"},
        {"event_date": "2026-07-21", "event_type": "OPEC_DECISION",
         "title": "Quota talks", "summary": "", "polarity": "mixed",
         "importance": "medium", "status": "active"},
    ]
    snap = _snap([_fact("inventories", "down", "wti.inventory.us_commercial")],
                 events=events)
    result = build(snap, assess(snap))
    by_id = {s["id"]: s for s in result["scenarios"]}
    assert any("Hormuz risk" in c for c in by_id["bullish"]["catalysts"])
    assert not any("Hormuz risk" in c for c in by_id["bearish"]["catalysts"])
    assert any("Quota talks" in c and "unclear" in c
               for c in by_id["base"]["catalysts"])


def test_empty_snapshot_gives_base_aligned_and_renders():
    snap = _snap([])
    result = build(snap, assess(snap))
    by_id = {s["id"]: s for s in result["scenarios"]}
    assert by_id["base"]["alignment"] == "aligned"
    assert by_id["bullish"]["alignment"] == "contrary"
    text = render(result)
    assert "WTI SCENARIOS" in text
    assert "not forecasts" in text
    text.encode("ascii")  # CLI output must stay ASCII-safe for Windows consoles
