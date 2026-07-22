# ADR-0012: Futures Market Structure via Computed Second-Month Yahoo Ticker

**Status:** Accepted
**Date:** 2026-07-22

## Context

Contango/backwardation is one of the most information-dense signals in oil:
the M1−M2 calendar spread directly reflects prompt physical tightness. The
full futures curve source was left open in ADR-0009. Candidates:

- **CME official data** — authoritative, but paid / no free API.
- **EIA futures contract series** — only a handful of contracts, publication lag.
- **Yahoo Finance individual contracts** — free, near-real-time, but tickers
  are contract-specific (`CL{monthCode}{yy}.NYM`) and roll every month.

## Decision

1. **Fetch the second-month WTI contract from Yahoo Finance** by computing the
   ticker inside the existing Yahoo connector: month codes `F..Z`, with the
   front contract assumed rolled after the ~21st of each month (CL contracts
   expire around 3 business days before the 25th of the month preceding
   delivery). Example: on 2026-07-22 the front month is Sep-26 (`CLU26`), so
   M2 is Oct-26 → `CLV26.NYM`.
2. **Store it as one rolling series** `wti.price.m2_close`: each ingest writes
   only a bounded recent window (≤45 days), so the series always reflects
   "the second-month contract as seen at that date" and old contract history
   cannot pollute historical spreads.
3. **Derive the `market_structure` fact** (M1−M2 spread, structure label,
   20-session trend, history percentile) in the snapshot; spot-vs-futures
   basis is a secondary detail where dates overlap. The fact enters the
   narrative as a full market signal (not inside the capped fundamental
   balance).

## Consequences

- Fragile, unofficial source — the same accepted risk as `CL=F` (ADR-0009).
  Connector isolation (ADR-0008) plus staleness bounds keep failures visible
  and the source replaceable in one file.
- The roll-day heuristic (day ≥ 21) can be a day or two off around expiry;
  the worst case is briefly comparing M1 against M3, which biases the spread
  slightly wider but never flips its sign regime. Accepted for Phase 2;
  an exact expiry calendar can replace the heuristic if it ever matters.
- The spread history percentile only becomes meaningful as the rolling series
  accumulates; the fact says how many overlapping sessions it is based on.
- Full-curve analytics (M1−M12, curvature) remain out of scope until a real
  curve source is justified.
