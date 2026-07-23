"""Phase 3 macro narrative: China + recession block (ADR-0013)."""

from mip.narrative import assess


def make_fact(fact_id, direction, label=None, detail=None, value=1.0,
              as_of="2026-07-01", percentile=None, stale=False):
    return {
        "id": fact_id,
        "label": label or fact_id,
        "series_id": f"test.{fact_id}",
        "as_of": as_of,
        "value": value,
        "direction": direction,
        "percentile": percentile,
        "detail": detail or f"{fact_id} is {direction}",
        "stale": stale,
    }


def make_snapshot(facts, missing=None):
    return {
        "asset": "WTI",
        "as_of": "2026-07-23",
        "facts": facts,
        "missing": missing or [],
        "stale_series": [],
        "quality_issues": [],
    }


def test_macro_block_is_capped():
    snap = make_snapshot([
        make_fact("china_pmi", "down", value=48.0),
        make_fact("china_crude_imports", "down"),
        make_fact("yield_curve", "down", value=-0.2),
        make_fact("financial_conditions", "up"),   # tighter = bearish
        make_fact("unemployment", "up"),
    ])
    result = assess(snap)
    macro = result["macro_balance"]
    assert macro["present"] == 5
    assert macro["votes"] == -5
    assert macro["contribution"] == -2  # capped
    assert macro["label"] == "headwind for oil demand"
    assert result["score"] == -2


def test_china_pmi_expansion_is_bullish():
    snap = make_snapshot([
        make_fact("china_pmi", "up", value=51.0),
        make_fact("china_crude_imports", "up"),
    ])
    result = assess(snap)
    assert result["macro_balance"]["label"] == "supportive for oil demand"
    assert result["score"] == 2


def test_macro_relevance_elevated_when_fundamentals_mixed():
    snap = make_snapshot([
        make_fact("inventories", "down"),   # +1
        make_fact("us_production", "up"),   # -1  -> mixed fundamentals
        make_fact("china_pmi", "down", value=48.0),
        make_fact("yield_curve", "down", value=-0.1),
        make_fact("financial_conditions", "up"),
    ])
    result = assess(snap)
    assert result["macro_relevance"]["label"] == "elevated"


def test_macro_relevance_secondary_when_fundamentals_dominate():
    snap = make_snapshot([
        make_fact("inventories", "down"),
        make_fact("cushing", "down"),
        make_fact("product_stocks", "down"),
        make_fact("refinery_util", "up"),   # strong tightening
        make_fact("china_pmi", "down", value=48.0),
        make_fact("china_crude_imports", "down"),
        make_fact("yield_curve", "down", value=-0.2),
    ])
    result = assess(snap)
    assert result["fundamental_balance"]["label"] == "tightening"
    assert result["macro_relevance"]["label"] == "secondary"


def test_macro_relevance_unavailable_without_phase3_data():
    snap = make_snapshot([make_fact("price_trend", "up")])
    result = assess(snap)
    assert result["macro_relevance"]["label"] == "unavailable"
