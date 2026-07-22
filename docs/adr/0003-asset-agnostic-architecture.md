# ADR-0003: Asset-Agnostic Architecture with Oil-Focused Domain Expertise

**Status:** Accepted
**Date:** 2026-07-22

## Context

The product focuses exclusively on WTI (ADR-0002), but the long-term vision includes other assets. Hardcoding the system around oil would make future expansion a rewrite.

## Decision

The internal architecture operates on an abstract asset model (market data, fundamentals, macro, news, events, sentiment, positioning, analysis). WTI is the first and deepest implementation of that model, not a special case baked into the core.

Oil-specific knowledge lives in domain modules and configuration, not in the core data model or pipeline.

## Consequences

- Adding a future asset means implementing connectors and domain modules, not changing the core.
- Guard against the opposite failure mode: do not build premature generic abstractions for hypothetical assets. The abstraction only needs to be as general as WTI plus an obvious second asset (e.g. Brent) would require.
