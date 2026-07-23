# ADR-0013: Phase 3 Macro Sources — China via chinadata.live, Recession via FRED

**Status:** Accepted
**Date:** 2026-07-23

## Context

Phase 3 deepens macro intelligence for WTI in a **deliberately slim** way:
China demand (PMI + crude imports) plus a small recession-risk set — not the
full FRED catalogue. Candidates for China were NBS direct (fragile API),
chinadata.live (free REST over NBS/GACC), and FRED/World Bank (stable but
China PMI is not available there).

## Decision

1. **China demand** comes through a new `chinadata` connector (ADR-0008):
   - Manufacturing PMI: `GET /api/v2/data/china-pmi` (NBS via chinadata.live)
   - Crude oil imports: `GET /api/v2/trade/hs/270900?flow=import` (GACC HS
     270900 monthly total `value_usd`)
   - No API key. Third-party aggregation accepted with the same isolation
     rules as Yahoo (connector boundary + staleness flags).
2. **Recession / financial-stress indicators** stay on the existing **FRED**
   connector, curated to three series only:
   - `T10Y2Y` — 10y−2y Treasury spread (yield-curve recession signal)
   - `NFCI` — Chicago Fed National Financial Conditions Index
   - `UNRATE` — US unemployment rate
3. Macro facts enter the narrative via a **capped macro contribution**
   (same pattern as fundamentals) plus an explicit **macro relevance**
   assessment: how much the current oil regime should weigh macro vs
   fundamentals. Broad FRED expansion (CPI, INDPRO catalogue, etc.) remains
   out of scope.

## Consequences

- Phase 3 adds one connector and five series; the core stays unchanged.
- chinadata.live longevity is unverified — if it breaks, PMI/imports go
  missing and confidence falls; replacement is a one-file connector change.
- Import values are in USD (customs value), not barrels — direction and
  YoY/MoM change are the analytical signal, not a physical volume level.
- Yield-curve / NFCI / unemployment are US-centric recession proxies; they
  complement China demand rather than replace it.
