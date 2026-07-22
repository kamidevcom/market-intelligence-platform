"""Unit tests for the assessment and change-detection logic (no network)."""

from mip.narrative import assess, diff_snapshots, history_rows


def make_fact(fact_id, direction, label=None, detail=None, as_of="2026-07-20",
              percentile=None, stale=False):
    return {
        "id": fact_id,
        "label": label or fact_id,
        "series_id": f"test.{fact_id}",
        "as_of": as_of,
        "value": 1.0,
        "direction": direction,
        "percentile": percentile,
        "detail": detail or f"{fact_id} is {direction}",
        "stale": stale,
    }


def make_snapshot(facts, missing=None, stale_series=None):
    return {
        "asset": "WTI",
        "as_of": "2026-07-22",
        "facts": facts,
        "missing": missing or [],
        "stale_series": stale_series or [],
        "quality_issues": [],
    }


def test_aligned_bullish_evidence_gives_bullish_bias():
    snap = make_snapshot([
        make_fact("price_trend", "up"),
        make_fact("inventories", "down"),   # draw = bullish
        make_fact("dollar", "down"),        # weak dollar = bullish
        make_fact("positioning", "up"),
    ])
    result = assess(snap)
    assert result["bias"] == "bullish"
    assert result["score"] == 4
    assert len(result["supporting"]) == 4
    assert result["counteracting"] == []


def test_bearish_bias_lists_supporting_as_aligned_with_bias():
    snap = make_snapshot([
        make_fact("price_trend", "down"),
        make_fact("inventories", "up"),
        make_fact("dollar", "up"),
    ])
    result = assess(snap)
    assert "bearish" in result["bias"]
    assert len(result["supporting"]) == 3  # aligned with the bearish bias


def test_stale_facts_do_not_contribute_direction():
    snap = make_snapshot(
        [make_fact("price_trend", "up", stale=True),
         make_fact("inventories", "up")],
        stale_series=["test.price_trend"],
    )
    result = assess(snap)
    assert result["score"] == -1  # only the inventory build counts


def test_missing_inputs_reduce_confidence():
    full = assess(make_snapshot([
        make_fact("price_trend", "up"),
        make_fact("inventories", "down"),
        make_fact("dollar", "down"),
        make_fact("positioning", "up"),
    ]))
    partial = assess(make_snapshot(
        [make_fact("price_trend", "up")],
        missing=["inventories", "dollar", "positioning"],
    ))
    order = ["Low", "Medium-Low", "Medium", "High"]
    assert order.index(partial["confidence"]) < order.index(full["confidence"])
    assert partial["confidence"] == "Low"


def test_confidence_never_numeric():
    result = assess(make_snapshot([make_fact("price_trend", "up")]))
    assert result["confidence"] in {"Low", "Medium-Low", "Medium", "High"}


def test_fundamental_balance_tightening():
    snap = make_snapshot([
        make_fact("inventories", "down"),      # crude draw
        make_fact("cushing", "down"),          # hub draw
        make_fact("product_stocks", "down"),   # product draws
        make_fact("refinery_util", "up"),      # strong runs
    ])
    result = assess(snap)
    balance = result["fundamental_balance"]
    assert balance["label"] == "tightening"
    assert balance["votes"] == 4
    # Contribution to the composite bias is capped.
    assert balance["contribution"] == 2
    assert result["score"] == 2


def test_fundamentals_cannot_swamp_market_signals():
    """Even with every fundamental bearish, capped contribution keeps the
    composite within reach of the market-signal facts."""
    snap = make_snapshot([
        make_fact("price_trend", "up"),
        make_fact("positioning", "up"),
        make_fact("inventories", "up"),
        make_fact("cushing", "up"),
        make_fact("product_stocks", "up"),
        make_fact("us_production", "up"),
        make_fact("opec_production", "up"),
    ])
    result = assess(snap)
    assert result["fundamental_balance"]["label"] == "loosening"
    assert result["fundamental_balance"]["votes"] == -5
    assert result["score"] == 0  # +2 market, -2 capped fundamentals


def test_no_fundamentals_reports_unknown_balance():
    result = assess(make_snapshot([make_fact("price_trend", "up")]))
    assert result["fundamental_balance"]["label"] == "unknown (no fundamental data)"
    assert result["fundamental_balance"]["contribution"] == 0


def test_diff_detects_direction_change_and_new_data():
    prev = make_snapshot([
        make_fact("price_trend", "up", as_of="2026-07-18"),
        make_fact("inventories", "down", as_of="2026-07-10"),
    ])
    curr = make_snapshot([
        make_fact("price_trend", "down", as_of="2026-07-21"),
        make_fact("inventories", "down", as_of="2026-07-17"),
    ])
    changes = diff_snapshots(curr, prev)
    assert any("direction changed up -> down" in c for c in changes)
    assert any("new data as of 2026-07-17" in c for c in changes)


def test_diff_with_no_previous_snapshot():
    curr = make_snapshot([make_fact("price_trend", "up")])
    changes = diff_snapshots(curr, None)
    assert changes == ["First snapshot - no previous state to compare against."]


def test_market_structure_is_a_market_signal_not_a_fundamental():
    """Backwardation counts as a full market signal outside the capped balance."""
    snap = make_snapshot([
        make_fact("price_trend", "up"),
        make_fact("market_structure", "up"),   # backwardation
    ])
    result = assess(snap)
    assert result["score"] == 2
    assert result["fundamental_balance"]["present"] == 0


def test_driver_ranking_orders_by_strength():
    """Measured extremes (percentile / seasonal deviation) outrank plain direction."""
    inv = make_fact("inventories", "down")
    inv["seasonal"] = {"deviation_pct": -8.0, "range_position": 10.0, "years_used": 5}
    snap = make_snapshot([
        make_fact("price_trend", "up"),                       # no magnitude -> weak
        make_fact("positioning", "up", percentile=95.0),      # extreme percentile
        inv,                                                  # strong seasonal deviation
    ])
    result = assess(snap)
    drivers = result["drivers_bullish"]
    assert [d["id"] for d in drivers] == ["positioning", "inventories", "price_trend"]
    assert drivers[0]["strength"] >= drivers[1]["strength"] >= drivers[2]["strength"]
    assert "percentile" in drivers[0]["strength_basis"]
    assert "seasonal" in drivers[1]["strength_basis"]


def test_conflicting_core_signals_are_named_in_confidence():
    snap = make_snapshot([
        make_fact("price_trend", "up", label="Price trend"),
        make_fact("positioning", "down", label="Managed money net positioning"),
    ])
    result = assess(snap)
    assert any("core signals conflict" in r and "Price trend" in r
               and "Managed money net positioning" in r
               for r in result["confidence_down"])


def test_seasonal_and_structure_agreement_raises_confidence():
    snap = make_snapshot([
        make_fact("inventories", "down"),        # below seasonal norm
        make_fact("market_structure", "up"),     # backwardation
    ])
    result = assess(snap)
    assert any("confirms the futures structure" in r for r in result["confidence_up"])


def make_stored_snapshot(created_at, bias, confidence, balance, facts):
    return {
        "created_at": created_at,
        "facts": make_snapshot(facts),
        "assessment": {
            "bias": bias, "confidence": confidence,
            "fundamental_balance": {"label": balance, "present": 1,
                                    "votes": 0, "contribution": 0},
        },
    }


def test_history_rows_report_transitions_and_reasons():
    history = [
        make_stored_snapshot("2026-07-20T10:00:00Z", "neutral / mixed", "Medium",
                             "balanced / mixed", [make_fact("price_trend", "flat")]),
        make_stored_snapshot("2026-07-21T10:00:00Z", "moderately bullish", "Medium",
                             "tightening", [make_fact("price_trend", "up",
                                                      label="Price trend")]),
    ]
    rows = history_rows(history)
    assert [r["date"] for r in rows] == ["2026-07-20", "2026-07-21"]
    assert rows[0]["changes"] == []
    assert rows[0]["bias_scale"] == 0
    assert rows[1]["bias_scale"] == 1
    joined = " | ".join(rows[1]["changes"])
    assert "bias neutral / mixed -> moderately bullish" in joined
    assert "balance balanced / mixed -> tightening" in joined
    assert "Price trend: flat -> up" in joined
