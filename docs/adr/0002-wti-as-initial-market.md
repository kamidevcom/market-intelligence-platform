# ADR-0002: WTI Crude Oil as the Initial and Only Market

**Status:** Accepted
**Date:** 2026-07-22

## Context

The project previously drifted from an oil-focused system toward covering many assets. Breadth diluted depth, and depth of domain expertise is the platform's main differentiator and portfolio value.

## Decision

The first version of the platform targets exactly one market: **WTI crude oil (CL)**. Expansion to other assets (Brent, natural gas, gold, etc.) is deferred until the oil-focused core is mature (Roadmap Phase 9).

## Consequences

- Domain knowledge, data sourcing, and analytics are built deep rather than wide.
- Feature requests for other assets are deprioritized by default.
- The architecture must still remain asset-agnostic (see ADR-0003) so this focus is a product decision, not a technical lock-in.
