# ADR-0008: External Data Sources via Independent Connectors

**Status:** Accepted
**Date:** 2026-07-22

## Context

The platform depends on many external sources (market data, EIA, FRED, news, events, positioning). Providers change pricing, availability, and APIs; some final provider choices (price data, news) are still open.

## Decision

Every external data provider is implemented as an **independent connector** behind a stable internal interface. The rest of the system consumes normalized data from the internal model and never talks to provider APIs directly.

## Consequences

- Providers can be added, replaced, or removed without architectural changes.
- Provider choice becomes a low-risk, reversible decision — final API selections can be made late (during Data Architecture design) without blocking design work.
- Each connector owns its own authentication, rate-limit handling, and raw-to-normalized mapping.
