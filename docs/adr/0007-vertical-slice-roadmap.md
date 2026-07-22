# ADR-0007: Vertical-Slice Development Instead of Horizontal Layers

**Status:** Accepted
**Date:** 2026-07-22

## Context

The original roadmap was layer-by-layer (all data ingestion first, then analytics, then intelligence). With that ordering, no intelligence output would exist for months, the architecture would be validated late, and a solo project risks losing direction.

## Decision

Development proceeds in **vertical slices**. Phase 1 delivers a thin end-to-end path: WTI price (OHLCV) + EIA weekly inventories + core FRED macro data, flowing through a normalized asset model into a simple, explainable market narrative. Each later phase deepens one dimension (fundamentals, macro, news/geopolitics, analytics, intelligence) of the already-working system.

## Consequences

- The ingestion → processing → analytics → intelligence pipeline is proven in Phase 1, under real data.
- The platform produces useful (if simple) intelligence output from the first implementation phase.
- Scope discipline is required per slice: news, geopolitics, scenarios, and dashboards are explicitly out of Phase 1.
