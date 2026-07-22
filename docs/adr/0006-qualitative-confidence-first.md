# ADR-0006: Qualitative Confidence Scale Before Numeric Scores

**Status:** Accepted
**Date:** 2026-07-22

## Context

Early drafts expressed confidence as precise percentages (e.g. "Confidence: 72%"). A precise-looking number without a statistical model behind it is false precision — exactly the black-box behavior the platform rejects (ADR-0004).

## Decision

Confidence in analytical conclusions starts as a qualitative scale — **Low / Medium / High** (with intermediate steps like Medium-High allowed) — always accompanied by explicit reasons that increase and decrease confidence.

Numeric confidence scores are deferred until they can be computed from a real underlying model (data quality, source agreement, historical reliability), at which point a new ADR records the methodology.

## Consequences

- All intelligence outputs use the qualitative scale plus listed reasons.
- Confidence expresses trust in the analytical conclusion, never a probability of price movement.
