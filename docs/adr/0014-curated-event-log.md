# ADR-0014: Phase 4 Starts with a Curated Event Log (Not a News API)

**Status:** Accepted
**Date:** 2026-07-23

## Context

Phase 4 in the master document covers news and geopolitical intelligence.
Free news APIs are thin, noisy, and easy to over-engineer (ADR-0004: the
platform explains markets; it does not replace judgment on geopolitics).
ADR-0011 already deferred an OPEC+ decision/event log to Phase 4's Event
model. data-architecture.md §1.7 notes that curated, human-in-the-loop
event tracking may be the right first step.

## Decision

1. **Phase 4 begins with a curated event log** entered by the analyst via
   CLI (`mip event add` / `mip events` / `mip event resolve`). No news API,
   no scraping, no LLM extraction in this slice.
2. **Event types** (extensible strings): `OPEC_DECISION`, `GEOPOLITICAL`,
   `SUPPLY_SHOCK`, `DEMAND_SHOCK`, `POLICY`, `OTHER`.
3. Each event carries `polarity` (`bullish` / `bearish` / `mixed` /
   `unclear`), `importance` (`low` / `medium` / `high`), and `status`
   (`active` / `resolved`). Active high-importance events may contribute
   at most **one** capped vote to the composite bias; all active events
   appear as explicit context in the narrative and dashboard so the
   human judgment stays visible.
4. News-provider selection and automated event extraction remain **open**
   and require a future ADR when (if) that work starts.

## Consequences

- Geopolitical and OPEC+ meeting context becomes first-class data without
  depending on fragile free news tiers.
- Bias history from the daily refresh and the event log accumulate
  together: "what did we believe, and what events were on the board?"
- The Event table is asset-tagged (`WTI` today) so multi-asset expansion
  later does not require a schema rewrite (ADR-0003).
- Analyst discipline is required: an empty event log is a visible gap,
  not a silent omission.
