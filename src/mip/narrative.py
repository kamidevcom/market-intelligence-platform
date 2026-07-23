"""Rule-based, explainable market narrative built from snapshots.

Design rules (ADR-0004, ADR-0006):
- every claim references a fact from the snapshot (traceable to series + date);
- bias comes with supporting AND counteracting factors;
- confidence is qualitative (Low/Medium/High) with explicit reasons;
- "what changed" compares against the previous snapshot.
"""

from __future__ import annotations

from typing import Any

from .config import SERIES_BY_ID

# How each fact's direction maps to an oil-price signal: +1 bullish, -1 bearish.
SIGNAL_MAP: dict[str, dict[str, int]] = {
    "price_trend": {"up": +1, "down": -1, "flat": 0},
    "market_structure": {"up": +1, "down": -1, "flat": 0},  # backwardation vs contango
    "dollar": {"up": -1, "down": +1, "flat": 0},
    "rates": {"up": -1, "down": +1, "flat": 0},
    "positioning": {"up": +1, "down": -1, "flat": 0},   # MM adding longs vs cutting
}

# Fundamental facts feed a structured supply/demand balance instead of voting
# individually (their combined contribution to the overall bias is capped so
# one data category cannot swamp the composite).
FUNDAMENTAL_MAP: dict[str, dict[str, int]] = {
    "inventories": {"down": +1, "up": -1, "flat": 0},      # draw = tightening
    "cushing": {"down": +1, "up": -1, "flat": 0},
    "product_stocks": {"down": +1, "up": -1, "flat": 0},   # product draws = firm demand
    "us_production": {"up": -1, "down": +1, "flat": 0},    # more supply = loosening
    "opec_production": {"up": -1, "down": +1, "flat": 0},
    "refinery_util": {"up": +1, "down": -1, "flat": 0},    # high runs = crude demand
}
# Context-only fundamentals (policy-driven or ambiguous): spr, net_imports.
FUNDAMENTAL_CONTRIBUTION_CAP = 2

# Phase 3 macro block (China demand + recession risk) — capped like fundamentals
# so a cluster of macro series cannot dominate the oil narrative (ADR-0013).
MACRO_MAP: dict[str, dict[str, int]] = {
    "china_pmi": {"up": +1, "down": -1, "flat": 0},
    "china_crude_imports": {"up": +1, "down": -1, "flat": 0},
    "yield_curve": {"up": +1, "down": -1, "flat": 0},          # steepening / positive
    "financial_conditions": {"up": -1, "down": +1, "flat": 0},  # NFCI up = tighter
    "unemployment": {"up": -1, "down": +1, "flat": 0},
}
MACRO_CONTRIBUTION_CAP = 2

# Active high-importance curated events may add at most one vote (ADR-0014).
EVENT_CONTRIBUTION_CAP = 1

BIAS_LABELS = [
    (4, "bullish"),
    (2, "moderately bullish"),
    (-1, "neutral / mixed"),
    (-3, "moderately bearish"),
]


def _signal(fact: dict[str, Any]) -> int:
    """Directional oil-price signal of a single fact (0 for stale/context facts)."""
    mapping = (SIGNAL_MAP.get(fact["id"])
               or FUNDAMENTAL_MAP.get(fact["id"])
               or MACRO_MAP.get(fact["id"]))
    if mapping is None or fact.get("stale"):
        return 0
    return mapping.get(fact["direction"], 0)


def _bias_label(score: int) -> str:
    for threshold, label in BIAS_LABELS:
        if score >= threshold:
            return label
    return "bearish"


def _strength(fact: dict[str, Any]) -> tuple[float, str]:
    """Transparent 0..1 strength of a directional fact, with its basis.

    Uses only data already on the fact: percentile extremity and/or seasonal
    deviation magnitude. Facts without either get a low default so measured
    extremes always outrank unmeasured directions.
    """
    measures: list[tuple[float, str]] = []
    pct = fact.get("percentile")
    if pct is not None:
        measures.append((abs(pct - 50) / 50, f"{pct:.0f}th percentile"))
    seasonal = fact.get("seasonal")
    if seasonal is not None:
        dev = seasonal["deviation_pct"]
        # 10% away from the seasonal norm saturates the scale.
        measures.append((min(abs(dev) / 10, 1.0),
                         f"{abs(dev):.1f}% vs seasonal norm"))
    if not measures:
        return 0.25, "direction only (no magnitude measure)"
    return max(measures)


def _fundamental_balance(snapshot: dict[str, Any]) -> dict[str, Any]:
    """Structured supply/demand assessment from the fundamental facts.

    Fundamentals vote inside this sub-assessment; their combined effect on the
    overall bias is capped so one data category cannot swamp the composite.
    """
    votes = 0
    present = 0
    for fact in snapshot["facts"]:
        if fact["id"] in FUNDAMENTAL_MAP:
            present += 1
            votes += _signal(fact)
    if votes >= 2:
        label = "tightening"
    elif votes <= -2:
        label = "loosening"
    elif present:
        label = "balanced / mixed"
    else:
        label = "unknown (no fundamental data)"
    contribution = max(-FUNDAMENTAL_CONTRIBUTION_CAP,
                       min(FUNDAMENTAL_CONTRIBUTION_CAP, votes))
    return {"label": label, "votes": votes, "present": present,
            "contribution": contribution}


def _macro_balance(snapshot: dict[str, Any]) -> dict[str, Any]:
    """Capped China + recession-risk contribution (ADR-0013)."""
    votes = 0
    present = 0
    for fact in snapshot["facts"]:
        if fact["id"] in MACRO_MAP:
            present += 1
            votes += _signal(fact)
    if votes >= 2:
        label = "supportive for oil demand"
    elif votes <= -2:
        label = "headwind for oil demand"
    elif present:
        label = "mixed / inconclusive"
    else:
        label = "unknown (no Phase-3 macro data)"
    contribution = max(-MACRO_CONTRIBUTION_CAP,
                       min(MACRO_CONTRIBUTION_CAP, votes))
    return {"label": label, "votes": votes, "present": present,
            "contribution": contribution}


def _macro_relevance(snapshot: dict[str, Any], balance: dict[str, Any],
                     macro: dict[str, Any]) -> dict[str, Any]:
    """How much the current oil regime should weigh macro vs fundamentals."""
    reasons: list[str] = []
    fund_votes = balance.get("votes", 0)
    macro_votes = macro.get("votes", 0)
    fund_present = balance.get("present", 0)
    macro_present = macro.get("present", 0)

    if macro_present == 0:
        return {"label": "unavailable", "reasons": ["Phase-3 macro inputs not ingested"]}

    # Strong one-sided fundamentals with conflicting macro -> macro is secondary.
    if fund_present >= 3 and abs(fund_votes) >= 3 and macro_votes != 0:
        if (fund_votes > 0) != (macro_votes > 0):
            reasons.append(
                f"fundamentals are clearly {balance['label']} while macro is "
                f"{macro['label']} — oil physical balance takes precedence")
            return {"label": "secondary", "reasons": reasons}

    # Fundamentals mixed/unknown and macro decisive -> elevated.
    if abs(fund_votes) <= 1 and abs(macro_votes) >= 2:
        reasons.append(
            "fundamentals are mixed; China/recession signals are the clearer directional input")
        return {"label": "elevated", "reasons": reasons}

    # China PMI in contraction is always worth flagging for oil demand.
    facts = {f["id"]: f for f in snapshot["facts"]}
    pmi = facts.get("china_pmi")
    if pmi and pmi.get("value", 50) < 50 and not pmi.get("stale"):
        reasons.append("China PMI below 50 — demand-side macro deserves attention")

    curve = facts.get("yield_curve")
    if curve and curve.get("value", 1) < 0 and not curve.get("stale"):
        reasons.append("yield curve inverted — recession-risk weight rises")

    if reasons:
        return {"label": "moderate", "reasons": reasons}

    reasons.append("macro and fundamental signals are both present without a clear dominance")
    return {"label": "moderate", "reasons": reasons}


def _event_contribution(snapshot: dict[str, Any]) -> dict[str, Any]:
    """Weak, capped directional vote from high-importance active events."""
    events = [e for e in snapshot.get("events", [])
              if e.get("status", "active") == "active"]
    votes = 0
    high = []
    for e in events:
        if e.get("importance") != "high":
            continue
        high.append(e)
        if e.get("polarity") == "bullish":
            votes += 1
        elif e.get("polarity") == "bearish":
            votes -= 1
    contribution = max(-EVENT_CONTRIBUTION_CAP,
                       min(EVENT_CONTRIBUTION_CAP, votes))
    return {
        "active": len(events),
        "high_importance": len(high),
        "votes": votes,
        "contribution": contribution,
        "events": events,
    }


# Core signals whose disagreement is worth naming explicitly in confidence.
CORE_SIGNALS = ("price_trend", "market_structure", "inventories", "positioning",
                "china_pmi")


def assess(snapshot: dict[str, Any]) -> dict[str, Any]:
    """Structured assessment: bias, ranked drivers, balances, confidence."""
    facts = {f["id"]: f for f in snapshot["facts"]}
    bullish: list[dict[str, Any]] = []
    bearish: list[dict[str, Any]] = []
    score = 0

    for fact in snapshot["facts"]:
        sig = _signal(fact)
        if fact["id"] in SIGNAL_MAP:
            score += sig  # fundamentals/macro contribute via capped balances below
        if sig == 0:
            continue
        strength, basis = _strength(fact)
        driver = {
            "id": fact["id"],
            "label": fact["label"],
            "detail": fact["detail"] + (" [STALE DATA]" if fact.get("stale") else ""),
            "strength": round(strength, 3),
            "strength_basis": basis,
        }
        (bullish if sig > 0 else bearish).append(driver)

    # Driver ranking: strongest evidence first, on a transparent measure.
    bullish.sort(key=lambda d: d["strength"], reverse=True)
    bearish.sort(key=lambda d: d["strength"], reverse=True)

    balance = _fundamental_balance(snapshot)
    macro = _macro_balance(snapshot)
    relevance = _macro_relevance(snapshot, balance, macro)
    events = _event_contribution(snapshot)
    score += balance["contribution"]
    score += macro["contribution"]
    score += events["contribution"]

    directional = [f for f in snapshot["facts"]
                   if (f["id"] in SIGNAL_MAP or f["id"] in FUNDAMENTAL_MAP
                       or f["id"] in MACRO_MAP)
                   and not f.get("stale")]
    bias = _bias_label(score) if directional else "unknown (insufficient data)"
    aligned_drivers, opposing_drivers = (
        (bearish, bullish) if score < 0 else (bullish, bearish))

    # --- Qualitative confidence with explicit reasons (ADR-0006) -----------
    conf_down: list[str] = []
    conf_up: list[str] = []
    n_signals = len(directional)

    if n_signals >= 4:
        conf_up.append(f"{n_signals} independent inputs contribute directional evidence")
    elif n_signals > 0:
        conf_down.append(f"only {n_signals} inputs available for direction")

    # Freshness: all directional inputs fresh raises confidence.
    if not snapshot.get("stale_series") and not snapshot.get("missing"):
        conf_up.append("all configured inputs are present and fresh")

    # Category-level agreement: independent data categories pointing one way.
    def _category(fact_id: str) -> str:
        sid = facts[fact_id]["series_id"]
        sdef = SERIES_BY_ID.get(sid)
        return sdef.category if sdef else "other"

    if score != 0:
        cat_votes: dict[str, int] = {}
        for f in directional:
            sig = _signal(f)
            if sig:
                cat_votes[_category(f["id"])] = cat_votes.get(_category(f["id"]), 0) + sig
        agreeing = sorted(c for c, v in cat_votes.items() if (v > 0) == (score > 0) and v != 0)
        if len(agreeing) >= 2:
            conf_up.append("independent data categories agree on direction: "
                           + ", ".join(agreeing))

    # Seasonal stock evidence confirming the futures-structure signal.
    inv, struct = facts.get("inventories"), facts.get("market_structure")
    if inv and struct and not inv.get("stale") and not struct.get("stale"):
        s_inv, s_struct = _signal(inv), _signal(struct)
        if s_inv != 0 and s_inv == s_struct:
            conf_up.append("seasonal inventory level confirms the futures structure signal")
        elif s_inv != 0 and s_struct != 0 and s_inv != s_struct:
            conf_down.append("inventories and futures structure disagree "
                             f"({inv['direction']} stocks vs {struct['direction']} structure)")

    # Conflicting core signals, named explicitly.
    core = [(fid, _signal(facts[fid])) for fid in CORE_SIGNALS
            if fid in facts and _signal(facts[fid]) != 0]
    for i, (fid_a, sig_a) in enumerate(core):
        for fid_b, sig_b in core[i + 1:]:
            if sig_a != sig_b and {fid_a, fid_b} != {"inventories", "market_structure"}:
                conf_down.append(
                    f"core signals conflict: {facts[fid_a]['label']} is "
                    f"{'bullish' if sig_a > 0 else 'bearish'} while "
                    f"{facts[fid_b]['label']} is {'bullish' if sig_b > 0 else 'bearish'}")

    if score != 0 and not opposing_drivers and len(aligned_drivers) >= 2:
        conf_up.append("no directional evidence contradicts the bias")
    elif score != 0 and len(opposing_drivers) >= len(aligned_drivers):
        conf_down.append("evidence is nearly balanced between bullish and bearish")

    for name in snapshot.get("missing", []):
        conf_down.append(f"missing input: {name}")
    for sid in snapshot.get("stale_series", []):
        conf_down.append(f"stale series excluded from direction: {sid}")

    vol = facts.get("implied_vol") or facts.get("realized_vol")
    if vol and vol.get("percentile") is not None and vol["percentile"] >= 80:
        conf_down.append(
            f"volatility in the {vol['percentile']:.0f}th percentile - regime may shift quickly")

    if relevance["label"] == "elevated":
        conf_up.append("macro relevance elevated: " + relevance["reasons"][0])
    elif relevance["label"] == "secondary":
        conf_up.append("macro relevance secondary: " + relevance["reasons"][0])

    if events["high_importance"]:
        conf_down.append(
            f"{events['high_importance']} high-importance curated event(s) are active "
            f"(human judgment required; ADR-0014)")
    elif events["active"]:
        conf_up.append(f"{events['active']} curated event(s) on the board (context only)")

    if len(conf_down) >= 3 or n_signals < 2:
        confidence = "Low"
    elif conf_down and len(conf_down) > len(conf_up):
        confidence = "Medium-Low"
    elif conf_up and not conf_down:
        confidence = "High"
    elif len(conf_up) >= len(conf_down):
        confidence = "Medium"
    else:
        confidence = "Medium-Low"

    return {
        "bias": bias,
        "score": score,
        "fundamental_balance": balance,
        "macro_balance": macro,
        "macro_relevance": relevance,
        "event_contribution": events,
        # Ranked driver objects (strongest first) for the dashboard/analysis.
        "drivers_bullish": bullish,
        "drivers_bearish": bearish,
        # Detail strings aligned with / against the bias (backward-compatible).
        "supporting": [d["detail"] for d in aligned_drivers],
        "counteracting": [d["detail"] for d in opposing_drivers],
        "confidence": confidence,
        "confidence_up": conf_up,
        "confidence_down": conf_down,
    }


# Qualitative bias labels mapped to -2..+2 for plotting only; the labels stay
# the analytical output (ADR-0006).
BIAS_SCALE = {
    "bullish": 2,
    "moderately bullish": 1,
    "neutral / mixed": 0,
    "moderately bearish": -1,
    "bearish": -2,
}


def bias_scale(bias: str) -> int | None:
    return BIAS_SCALE.get(bias)


def history_rows(history: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Chronological view rows from stored snapshots (oldest first).

    Each row: date, bias, bias_scale, confidence, balance, changes (vs the
    previous stored snapshot: bias/confidence/balance transitions plus the
    direction flips that drove them).
    """
    rows: list[dict[str, Any]] = []
    prev: dict[str, Any] | None = None
    for snap in history:
        a = snap["assessment"]
        balance = (a.get("fundamental_balance") or {}).get("label", "unknown")
        changes: list[str] = []
        if prev is not None:
            pa = prev["assessment"]
            if a["bias"] != pa["bias"]:
                changes.append(f"bias {pa['bias']} -> {a['bias']}")
            if a["confidence"] != pa["confidence"]:
                changes.append(f"confidence {pa['confidence']} -> {a['confidence']}")
            prev_balance = (pa.get("fundamental_balance") or {}).get("label", "unknown")
            if balance != prev_balance:
                changes.append(f"balance {prev_balance} -> {balance}")
            # Direction flips explain the transitions above.
            prev_facts = {f["id"]: f for f in prev["facts"].get("facts", [])}
            for fact in snap["facts"].get("facts", []):
                old = prev_facts.get(fact["id"])
                if old and fact["direction"] != old["direction"]:
                    changes.append(f"{fact['label']}: {old['direction']} -> {fact['direction']}")
        rows.append({
            "date": snap["created_at"][:10],
            "created_at": snap["created_at"],
            "bias": a["bias"],
            "bias_scale": bias_scale(a["bias"]),
            "confidence": a["confidence"],
            "balance": balance,
            "changes": changes,
        })
        prev = snap
    return rows


def diff_snapshots(current: dict[str, Any], previous: dict[str, Any] | None) -> list[str]:
    """Human-readable 'what changed' between two snapshots."""
    if previous is None:
        return ["First snapshot - no previous state to compare against."]
    prev_facts = {f["id"]: f for f in previous.get("facts", [])}
    changes: list[str] = []
    for fact in current["facts"]:
        old = prev_facts.get(fact["id"])
        if old is None:
            changes.append(f"New input available: {fact['label']}.")
            continue
        if fact["direction"] != old["direction"]:
            changes.append(
                f"{fact['label']}: direction changed {old['direction']} -> {fact['direction']} "
                f"({fact['detail']})")
        elif fact["as_of"] != old["as_of"]:
            changes.append(f"{fact['label']}: new data as of {fact['as_of']} "
                           f"(was {old['as_of']}), direction unchanged ({fact['direction']}).")
    for f_id, old in prev_facts.items():
        if f_id not in {f["id"] for f in current["facts"]}:
            changes.append(f"Input no longer available: {old['label']}.")
    return changes or ["No meaningful changes since the previous snapshot."]


def render(snapshot: dict[str, Any], assessment: dict[str, Any],
           changes: list[str]) -> str:
    """Plain-text narrative for CLI output."""
    lines: list[str] = []
    lines.append(f"WTI MARKET STATE - {snapshot['as_of']}")
    lines.append("=" * 60)
    lines.append("")
    lines.append(f"Bias: {assessment['bias']}    Confidence: {assessment['confidence']}")
    balance = assessment.get("fundamental_balance")
    if balance and balance["present"]:
        lines.append(f"Supply/demand balance: {balance['label']} "
                     f"({balance['present']} fundamental inputs)")
    macro = assessment.get("macro_balance")
    if macro and macro["present"]:
        lines.append(f"Macro (China/recession): {macro['label']} "
                     f"({macro['present']} inputs)")
    relevance = assessment.get("macro_relevance")
    if relevance and relevance.get("label") not in (None, "unavailable"):
        lines.append(f"Macro relevance: {relevance['label']}")
        for reason in relevance.get("reasons", [])[:2]:
            lines.append(f"  . {reason}")
    events = snapshot.get("events") or []
    if events:
        lines.append(f"Active curated events: {len(events)}")
        for e in events[:5]:
            lines.append(
                f"  ! [{e['event_date']}] {e['event_type']} / {e['polarity']} / "
                f"{e['importance']}: {e['title']}")
    lines.append("")

    if assessment["supporting"]:
        lines.append("Factors aligned with the bias:")
        lines.extend(f"  + {s}" for s in assessment["supporting"])
        lines.append("")
    if assessment["counteracting"]:
        lines.append("Counteracting factors:")
        lines.extend(f"  - {s}" for s in assessment["counteracting"])
        lines.append("")

    directional_ids = set(SIGNAL_MAP) | set(FUNDAMENTAL_MAP) | set(MACRO_MAP)
    neutral = [f["detail"] for f in snapshot["facts"]
               if _signal(f) == 0 and f["id"] in directional_ids and not f.get("stale")]
    context = [f["detail"] for f in snapshot["facts"] if f["id"] not in directional_ids]
    if neutral:
        lines.append("Neutral / balanced:")
        lines.extend(f"  . {s}" for s in neutral)
        lines.append("")
    if context:
        lines.append("Context (non-directional):")
        lines.extend(f"  . {s}" for s in context)
        lines.append("")

    lines.append(f"Confidence: {assessment['confidence']}")
    for reason in assessment["confidence_up"]:
        lines.append(f"  + {reason}")
    for reason in assessment["confidence_down"]:
        lines.append(f"  - {reason}")
    lines.append("")

    lines.append("What changed:")
    lines.extend(f"  * {c}" for c in changes)
    lines.append("")

    if snapshot.get("missing"):
        lines.append("Missing inputs (narrative is partial):")
        lines.extend(f"  ! {m}" for m in snapshot["missing"])
        lines.append("")
    if snapshot.get("quality_issues"):
        lines.append("Data quality findings:")
        lines.extend(f"  ! {q}" for q in snapshot["quality_issues"])
        lines.append("")

    lines.append("Every claim above is derived from a stored series and observation date.")
    lines.append("This is analytical state description, not a trade recommendation.")
    return "\n".join(lines)
