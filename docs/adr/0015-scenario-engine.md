# ADR-0015: Rule-Based Scenario Engine and Explicit Contradiction Detection

**Status:** Accepted
**Date:** 2026-07-23

## Context

Scenario-based thinking is a non-negotiable product principle (master
document, principle 2): bullish / bearish / base scenarios with catalysts
and invalidation conditions, never a single deterministic forecast. Until
now the platform produced a bias with evidence but no scenarios, and
contradictions between signals only appeared indirectly inside the
confidence reasons. Phase 6 of the roadmap lists scenario generation,
risk analysis and contradiction detection.

A model-driven or probabilistic scenario generator would violate ADR-0006
(no numeric confidence until a real model backs it) and ADR-0004
(explainability first).

## Decision

1. **A deterministic, rule-based scenario engine** (`src/mip/scenarios.py`)
   builds exactly three scenarios — bullish, bearish, base — from the same
   snapshot + assessment that produce the narrative. No new data sources,
   no persistence: scenarios are a pure function of stored state and are
   reproducible from any snapshot.
2. Each scenario carries four explainable parts:
   - **thesis** — one sentence describing the path;
   - **evidence** — current facts already pointing this way (from the
     ranked drivers);
   - **catalysts** — concrete developments that would push the market this
     way, derived only from facts present in the snapshot and active
     curated events (ADR-0014);
   - **invalidation** — observable conditions that would weaken the
     scenario, phrased against the same monitored series.
3. **Alignment, not probability.** Scenarios are labeled qualitatively:
   the one matching the current bias is "aligned with current evidence",
   the opposite is "contrary to current evidence", base is the
   "default / consolidation path". No percentages, no rankings beyond
   this (ADR-0006).
4. **Contradiction detection becomes a first-class output**: pairwise
   conflicts among core signals (price trend, market structure,
   inventories, positioning, China PMI), inventories-vs-structure, and
   fundamentals-vs-macro balance disagreement are emitted as a structured
   list, shown in the CLI and dashboard — not buried in confidence
   reasons.
5. Surfaces: new CLI command `mip scenarios`; a Scenarios section on the
   dashboard (EN/FA). The plain narrative output stays unchanged.

## Consequences

- Principle 2 (scenario-based thinking) is now implemented end-to-end
  with zero new external dependencies.
- Scenario text is rule-generated from monitored series, so every
  catalyst / invalidation line is traceable and testable.
- When a future news feed or model lands (open ADRs), it can enrich
  catalysts without changing the scenario contract.
- The engine deliberately produces conservative, template-based prose;
  richer language is an explicit later decision (LLM integration is an
  open item), not something to smuggle in here.
