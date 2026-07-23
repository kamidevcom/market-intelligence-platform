"""Rule-based scenario engine and contradiction detection (ADR-0015).

Builds exactly three scenarios (bullish / bearish / base) as a pure function
of the same snapshot + assessment that produce the narrative:
- evidence comes from the ranked drivers (traceable to series + dates);
- catalysts and invalidation conditions are template rules keyed ONLY on
  facts actually present in the snapshot and on active curated events;
- alignment is qualitative (ADR-0006): no probabilities, no rankings.

Contradictions between core signals are emitted as a structured list so the
disagreements are first-class output, not a side note inside confidence.
"""

from __future__ import annotations

from typing import Any

from .narrative import CORE_SIGNALS, _signal

# Qualitative standing of each scenario relative to today's evidence.
ALIGNMENT_LABELS = {
    "aligned": "aligned with current evidence",
    "contrary": "requires current evidence to turn",
    "base": "default / consolidation path",
}

_TOP_EVIDENCE = 4  # strongest drivers quoted per scenario


def _fresh_facts(snapshot: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {f["id"]: f for f in snapshot["facts"] if not f.get("stale")}


def _active_events(snapshot: dict[str, Any]) -> list[dict[str, Any]]:
    return [e for e in snapshot.get("events") or []
            if e.get("status", "active") == "active"]


def _event_line(e: dict[str, Any]) -> str:
    return (f"active event [{e['event_date']}] {e['event_type']}: "
            f"{e['title']} (importance: {e['importance']})")


# ---------------------------------------------------------------------------
# Catalysts: concrete developments that would push the market one way.
# Every rule requires the referenced fact to exist (and be fresh) so each
# line stays traceable to a monitored series.
# ---------------------------------------------------------------------------

def _bullish_catalysts(facts: dict[str, Any],
                       events: list[dict[str, Any]]) -> list[str]:
    out: list[str] = []
    inv = facts.get("inventories")
    if inv:
        if inv["direction"] == "down":
            out.append("US commercial crude draws continuing or deepening "
                       "versus the 5-year seasonal norm")
        else:
            out.append("US commercial crude inventories turning to sustained draws")
    struct = facts.get("market_structure")
    if struct:
        if struct["direction"] == "up":
            out.append("M1-M2 backwardation widening further (prompt tightness)")
        else:
            out.append("M1-M2 spread flipping into backwardation")
    pos = facts.get("positioning")
    if pos:
        if pos["direction"] == "up":
            out.append("managed money continuing to add net length")
        else:
            out.append("managed money rebuilding net length from current levels")
    dollar = facts.get("dollar")
    if dollar:
        out.append("broad US dollar weakening (classic oil-dollar channel)"
                   if dollar["direction"] != "down"
                   else "US dollar weakness extending")
    pmi = facts.get("china_pmi")
    if pmi:
        if pmi.get("value", 50) < 50:
            out.append("China manufacturing PMI recovering above 50")
        else:
            out.append("China PMI holding expansionary alongside firm crude imports")
    opec = facts.get("opec_production")
    if opec:
        out.append("OPEC+ supply restraint (production trending lower in EIA STEO)")
    out += [_event_line(e) for e in events if e.get("polarity") == "bullish"]
    return out


def _bearish_catalysts(facts: dict[str, Any],
                       events: list[dict[str, Any]]) -> list[str]:
    out: list[str] = []
    inv = facts.get("inventories")
    if inv:
        if inv["direction"] == "up":
            out.append("US commercial crude builds continuing above the "
                       "5-year seasonal norm")
        else:
            out.append("US commercial crude inventories flipping to sustained builds")
    struct = facts.get("market_structure")
    if struct:
        if struct["direction"] == "down":
            out.append("M1-M2 contango deepening (weak prompt demand)")
        else:
            out.append("M1-M2 spread rolling over into contango")
    pos = facts.get("positioning")
    if pos:
        out.append("managed money liquidating net length"
                   if pos["direction"] != "down"
                   else "managed money long liquidation extending")
    dollar = facts.get("dollar")
    if dollar:
        out.append("sustained broad US dollar strength")
    pmi = facts.get("china_pmi")
    if pmi:
        if pmi.get("value", 50) < 50:
            out.append("China manufacturing PMI deteriorating further below 50")
        else:
            out.append("China manufacturing PMI dropping below 50")
    curve = facts.get("yield_curve")
    if curve:
        out.append("US recession signals intensifying (yield curve / "
                   "financial conditions / unemployment)")
    prod = facts.get("us_production")
    if prod:
        out.append("US crude production grinding higher")
    opec = facts.get("opec_production")
    if opec:
        out.append("OPEC+ adding supply back (production trending higher in EIA STEO)")
    out += [_event_line(e) for e in events if e.get("polarity") == "bearish"]
    return out


# ---------------------------------------------------------------------------
# Invalidation: observable conditions on monitored series that would weaken
# the scenario. Phrased as concrete triggers, not vague warnings.
# ---------------------------------------------------------------------------

def _bullish_invalidation(facts: dict[str, Any]) -> list[str]:
    out: list[str] = []
    if "inventories" in facts:
        out.append("two consecutive weekly US commercial crude builds above "
                   "the 5-year seasonal norm")
    if "market_structure" in facts:
        out.append("M1-M2 spread settling back into contango")
    if "positioning" in facts:
        out.append("managed money net length falling while price stalls")
    if "china_pmi" in facts:
        out.append("China PMI printing below 50 for two consecutive months")
    if "dollar" in facts:
        out.append("a sustained breakout higher in the broad US dollar index")
    return out


def _bearish_invalidation(facts: dict[str, Any]) -> list[str]:
    out: list[str] = []
    if "inventories" in facts:
        out.append("two consecutive weekly US commercial crude draws below "
                   "the 5-year seasonal norm")
    if "market_structure" in facts:
        out.append("M1-M2 spread flipping into (or widening) backwardation")
    if "positioning" in facts:
        out.append("managed money rebuilding net length")
    if "china_pmi" in facts:
        out.append("China PMI recovering above 50 with rising crude imports")
    if "yield_curve" in facts:
        out.append("US recession signals easing (curve re-steepening, "
                    "financial conditions loosening)")
    return out


def _base_scenario(facts: dict[str, Any], events: list[dict[str, Any]],
                   assessment: dict[str, Any]) -> dict[str, Any]:
    evidence: list[str] = []
    bull = assessment.get("drivers_bullish", [])
    bear = assessment.get("drivers_bearish", [])
    if bull and bear:
        evidence.append(
            f"evidence is split: {len(bull)} bullish vs {len(bear)} bearish "
            "directional inputs")
    directional = {"price_trend", "market_structure", "inventories",
                   "positioning", "china_pmi", "dollar"}
    neutral = [f for fid, f in facts.items()
               if fid in directional and _signal(f) == 0]
    evidence += [f"{f['label']}: {f['detail']}" for f in neutral[:3]]

    catalysts = ["directional inputs staying mixed (no category alignment)"]
    watch = [e for e in events if e.get("polarity") in ("mixed", "unclear")]
    catalysts += [_event_line(e) + " - impact still unclear" for e in watch]

    invalidation = [
        "multiple independent data categories aligning in one direction "
        "(composite bias moving beyond moderately bullish/bearish)"]
    return {
        "id": "base",
        "thesis": ("WTI consolidates in a range while bullish and bearish "
                   "evidence offset; neither side has enough confirmation "
                   "to force a trend."),
        "evidence": evidence,
        "catalysts": catalysts,
        "invalidation": invalidation,
    }


def _contradictions(snapshot: dict[str, Any],
                    assessment: dict[str, Any]) -> list[dict[str, Any]]:
    """Explicit pairwise conflicts among core and composite signals."""
    facts = {f["id"]: f for f in snapshot["facts"]}
    out: list[dict[str, Any]] = []

    core = [(fid, _signal(facts[fid])) for fid in CORE_SIGNALS if fid in facts]
    core = [(fid, sig) for fid, sig in core if sig != 0]
    for i, (fid_a, sig_a) in enumerate(core):
        for fid_b, sig_b in core[i + 1:]:
            if sig_a != sig_b:
                out.append({
                    "facts": [fid_a, fid_b],
                    "description": (
                        f"{facts[fid_a]['label']} is "
                        f"{'bullish' if sig_a > 0 else 'bearish'} while "
                        f"{facts[fid_b]['label']} is "
                        f"{'bullish' if sig_b > 0 else 'bearish'}"),
                })

    bal = assessment.get("fundamental_balance") or {}
    mac = assessment.get("macro_balance") or {}
    if bal.get("label") == "tightening" and mac.get("label") == "headwind for oil demand":
        out.append({
            "facts": ["fundamental_balance", "macro_balance"],
            "description": ("physical balance is tightening while the macro "
                            "demand environment is a headwind - physical "
                            "strength may fade if macro weakness persists"),
        })
    elif bal.get("label") == "loosening" and mac.get("label") == "supportive for oil demand":
        out.append({
            "facts": ["fundamental_balance", "macro_balance"],
            "description": ("physical balance is loosening while the macro "
                            "demand environment is supportive - watch whether "
                            "demand strength absorbs the extra supply"),
        })

    pt = facts.get("price_trend")
    if pt and not pt.get("stale"):
        sig = _signal(pt)
        if sig > 0 and bal.get("label") == "loosening":
            out.append({
                "facts": ["price_trend", "fundamental_balance"],
                "description": ("price is trending higher while the physical "
                                "balance is loosening - the move lacks "
                                "fundamental confirmation"),
            })
        elif sig < 0 and bal.get("label") == "tightening":
            out.append({
                "facts": ["price_trend", "fundamental_balance"],
                "description": ("price is trending lower while the physical "
                                "balance is tightening - the sell-off lacks "
                                "fundamental confirmation"),
            })
    return out


def build(snapshot: dict[str, Any], assessment: dict[str, Any]) -> dict[str, Any]:
    """Three qualitative scenarios + contradictions from stored state only."""
    facts = _fresh_facts(snapshot)
    events = _active_events(snapshot)
    bias = assessment.get("bias", "")
    bal_label = (assessment.get("fundamental_balance") or {}).get("label", "")
    ev_contrib = (assessment.get("event_contribution") or {}).get("contribution", 0)

    # Thesis qualifiers reflect what the evidence actually says today.
    bull_qualifier = ""
    if bal_label == "tightening":
        bull_qualifier = " led by a tightening physical balance"
    elif ev_contrib > 0:
        bull_qualifier = " supported by an active supply/geopolitical risk premium"
    bear_qualifier = ""
    if bal_label == "loosening":
        bear_qualifier = " led by a loosening physical balance"
    elif ev_contrib < 0:
        bear_qualifier = " reinforced by active bearish events"

    bullish = {
        "id": "bullish",
        "thesis": (f"WTI extends higher{bull_qualifier}; dips find buyers "
                   "while tightness signals persist."),
        "evidence": [d["detail"] for d in
                     assessment.get("drivers_bullish", [])[:_TOP_EVIDENCE]],
        "catalysts": _bullish_catalysts(facts, events),
        "invalidation": _bullish_invalidation(facts),
    }
    bearish = {
        "id": "bearish",
        "thesis": (f"WTI breaks lower{bear_qualifier}; rallies fade while "
                   "supply comfort and demand risk dominate."),
        "evidence": [d["detail"] for d in
                     assessment.get("drivers_bearish", [])[:_TOP_EVIDENCE]],
        "catalysts": _bearish_catalysts(facts, events),
        "invalidation": _bearish_invalidation(facts),
    }
    base = _base_scenario(facts, events, assessment)

    # Qualitative alignment (no probabilities - ADR-0006).
    if "bullish" in bias:
        bullish["alignment"], bearish["alignment"], base["alignment"] = (
            "aligned", "contrary", "base")
    elif "bearish" in bias:
        bullish["alignment"], bearish["alignment"], base["alignment"] = (
            "contrary", "aligned", "base")
    else:
        bullish["alignment"], bearish["alignment"], base["alignment"] = (
            "contrary", "contrary", "aligned")

    return {
        "as_of": snapshot["as_of"],
        "bias": bias,
        "scenarios": [bullish, base, bearish],
        "contradictions": _contradictions(snapshot, assessment),
    }


def render(result: dict[str, Any]) -> str:
    """Plain-text scenarios for the CLI (ASCII-safe for Windows consoles)."""
    lines: list[str] = []
    lines.append(f"WTI SCENARIOS - {result['as_of']}   (current bias: {result['bias']})")
    lines.append("=" * 70)
    for scn in result["scenarios"]:
        lines.append("")
        lines.append(f"[{scn['id'].upper()}] {ALIGNMENT_LABELS[scn['alignment']]}")
        lines.append(f"  Thesis: {scn['thesis']}")
        if scn["evidence"]:
            lines.append("  Current evidence:")
            lines.extend(f"    + {e}" for e in scn["evidence"])
        if scn["catalysts"]:
            lines.append("  Catalysts:")
            lines.extend(f"    > {c}" for c in scn["catalysts"])
        if scn["invalidation"]:
            lines.append("  Invalidation:")
            lines.extend(f"    x {c}" for c in scn["invalidation"])
    lines.append("")
    if result["contradictions"]:
        lines.append("Contradictions in the evidence:")
        lines.extend(f"  ! {c['description']}" for c in result["contradictions"])
    else:
        lines.append("No explicit contradictions among core signals.")
    lines.append("")
    lines.append("Scenarios are rule-generated analytical paths from stored evidence,")
    lines.append("not forecasts or recommendations (ADR-0015).")
    return "\n".join(lines)
