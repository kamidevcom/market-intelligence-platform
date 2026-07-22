# ADR-0011: OPEC+ Production Data via EIA STEO (History Only)

**Status:** Accepted
**Date:** 2026-07-22

## Context

Phase 2 needs OPEC+ supply data. OPEC publishes no API; the Monthly Oil Market
Report is a PDF. Candidates considered in `docs/data-architecture.md` §1.6:
OPEC MOMR (PDF scraping), EIA STEO series (API), curated event log.

## Decision

1. **OPEC crude production numbers come from the EIA STEO API** (series
   `COPR_OPEC`, monthly, Mbbl/d) through the existing EIA connector — no new
   provider, no PDF scraping.
2. **Forecast months are excluded at ingest.** STEO is a forecast product;
   only periods before the current month are stored, so every observation in
   the database remains a historical fact, never a projection (consistent with
   ADR-0004: the platform reasons over evidence, scenarios handle the future).
3. A **curated OPEC+ decision/event log** (meeting outcomes, quota changes) is
   deferred to Phase 4 (news & geopolitical intelligence), where the Event
   model is introduced for all event types at once.

## Consequences

- OPEC supply trend is available now at zero cost and through an
  already-tested connector; monthly granularity is accepted as sufficient for
  regime-level analysis.
- EIA's estimate of OPEC production is itself revised over time; the
  revision-aware store captures those changes.
- Meeting-level OPEC+ intelligence (announcements, compliance narratives)
  remains a known gap until Phase 4.
