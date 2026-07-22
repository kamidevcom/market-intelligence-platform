# ADR-0005: MMIE as a Decision-Support Module, Not the Platform Core

**Status:** Accepted
**Date:** 2026-07-22

## Context

MMIE is an existing decision-support project. Earlier thinking positioned it as the center of the system, which pulled the whole project toward being a trading-decision tool rather than a market-intelligence platform.

## Decision

MMIE is one **decision-support module** inside the larger Market Intelligence Platform (Roadmap Phase 8). It must not define the platform's architecture or identity.

The separation of concerns:

- **Market Intelligence Platform:** understand the market.
- **MMIE:** help evaluate a trading decision based on market conditions, consuming data and insights the platform produces.

## Consequences

- No core component may depend on MMIE; MMIE depends on the platform, not the reverse.
- MMIE integration is deferred until the intelligence core is working (after Phase 6-7).
- This keeps the platform from becoming another trading signal system (see ADR-0004).
