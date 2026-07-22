"""Rule-based, explainable market narrative built from snapshots.

Design rules (ADR-0004, ADR-0006):
- every claim references a fact from the snapshot (traceable to series + date);
- bias comes with supporting AND counteracting factors;
- confidence is qualitative (Low/Medium/High) with explicit reasons;
- "what changed" compares against the previous snapshot.
"""

from __future__ import annotations

from typing import Any

# How each fact's direction maps to an oil-price signal: +1 bullish, -1 bearish.
SIGNAL_MAP: dict[str, dict[str, int]] = {
    "price_trend": {"up": +1, "down": -1, "flat": 0},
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

BIAS_LABELS = [
    (4, "bullish"),
    (2, "moderately bullish"),
    (-1, "neutral / mixed"),
    (-3, "moderately bearish"),
]


def _signal(fact: dict[str, Any]) -> int:
    """Directional oil-price signal of a single fact (0 for stale/context facts)."""
    mapping = SIGNAL_MAP.get(fact["id"]) or FUNDAMENTAL_MAP.get(fact["id"])
    if mapping is None or fact.get("stale"):
        return 0
    return mapping.get(fact["direction"], 0)


def _bias_label(score: int) -> str:
    for threshold, label in BIAS_LABELS:
        if score >= threshold:
            return label
    return "bearish"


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


def assess(snapshot: dict[str, Any]) -> dict[str, Any]:
    """Structured assessment: bias, factors, fundamental balance, confidence."""
    facts = {f["id"]: f for f in snapshot["facts"]}
    supporting: list[str] = []
    counteracting: list[str] = []
    score = 0

    for fact in snapshot["facts"]:
        sig = _signal(fact)
        if fact["id"] in SIGNAL_MAP:
            score += sig  # fundamentals contribute via the capped balance below
        line = fact["detail"] + (" [STALE DATA]" if fact.get("stale") else "")
        if sig > 0:
            supporting.append(line)
        elif sig < 0:
            counteracting.append(line)

    balance = _fundamental_balance(snapshot)
    score += balance["contribution"]

    directional = [f for f in snapshot["facts"]
                   if (f["id"] in SIGNAL_MAP or f["id"] in FUNDAMENTAL_MAP)
                   and not f.get("stale")]
    bias = _bias_label(score) if directional else "unknown (insufficient data)"
    if score < 0:
        supporting, counteracting = counteracting, supporting  # supporting = aligned with bias

    # --- Qualitative confidence with explicit reasons (ADR-0006) -----------
    conf_down: list[str] = []
    conf_up: list[str] = []
    n_signals = len(directional)

    if n_signals >= 4:
        conf_up.append(f"{n_signals} independent inputs contribute directional evidence")
    elif n_signals > 0:
        conf_down.append(f"only {n_signals} inputs available for direction")

    aligned = sum(1 for f in directional if _signal(f) != 0 and (_signal(f) > 0) == (score > 0))
    conflicting = sum(1 for f in directional if _signal(f) != 0 and (_signal(f) > 0) != (score > 0))
    if score != 0 and conflicting == 0 and aligned >= 2:
        conf_up.append("no directional evidence contradicts the bias")
    elif conflicting >= aligned and score != 0:
        conf_down.append("evidence is nearly balanced between bullish and bearish")

    for name in snapshot.get("missing", []):
        conf_down.append(f"missing input: {name}")
    for sid in snapshot.get("stale_series", []):
        conf_down.append(f"stale series excluded from direction: {sid}")

    vol = facts.get("implied_vol") or facts.get("realized_vol")
    if vol and vol.get("percentile") is not None and vol["percentile"] >= 80:
        conf_down.append(
            f"volatility in the {vol['percentile']:.0f}th percentile - regime may shift quickly")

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
        "supporting": supporting,
        "counteracting": counteracting,
        "confidence": confidence,
        "confidence_up": conf_up,
        "confidence_down": conf_down,
    }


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
    lines.append("")

    if assessment["supporting"]:
        lines.append("Factors aligned with the bias:")
        lines.extend(f"  + {s}" for s in assessment["supporting"])
        lines.append("")
    if assessment["counteracting"]:
        lines.append("Counteracting factors:")
        lines.extend(f"  - {s}" for s in assessment["counteracting"])
        lines.append("")

    directional_ids = set(SIGNAL_MAP) | set(FUNDAMENTAL_MAP)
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
