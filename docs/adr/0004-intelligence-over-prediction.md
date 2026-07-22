# ADR-0004: Market Intelligence over Signal Generation and Prediction

**Status:** Accepted
**Date:** 2026-07-22

## Context

Most retail-oriented tools answer "should I buy or sell?" with opaque scores. Oil markets are driven by complex, partly unpredictable systems (geopolitics, OPEC+ policy, macro shocks), so deterministic prediction is both unreliable and undifferentiated.

## Decision

The platform's core purpose is **understanding**, not prediction:

- It explains what is happening, why, what changed, and what scenarios are plausible.
- Every major conclusion carries supporting evidence, contradicting evidence, and a confidence assessment (see ADR-0006).
- The future is expressed as structured scenarios (bullish / bearish / base) with catalysts and invalidation conditions, never as a single deterministic forecast.
- The system supports a human analyst in the loop; it does not replace human judgment, especially for geopolitics and unexpected events.

## Consequences

- "Black-box" outputs (bare scores without reasoning) are rejected by design.
- Prediction features may exist later as a secondary capability but never define the product.
- Every new feature must pass the test: "Does this help the user understand the market better?"
