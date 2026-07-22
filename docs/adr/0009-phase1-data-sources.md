# ADR-0009: Phase 1 Data Sources — Yahoo Finance, EIA, FRED, CFTC

**Status:** Accepted
**Date:** 2026-07-22

## Context

The Phase 1 vertical slice (ADR-0007) needs WTI price data, US crude inventories, core macro context, and (early Phase 2) positioning data. Source options were researched in July 2026; details in `docs/data-architecture.md`.

## Decision

Phase 1 (and early Phase 2) runs on exactly four connectors, all free:

1. **Yahoo Finance via `yfinance`** — WTI front-month continuous OHLCV (`CL=F`) and oil implied volatility (`^OVX`). Unofficial API, no key.
2. **EIA Open Data API v2** — US weekly crude inventories (Phase 1: total commercial stocks; Phase 2: Cushing, SPR, production, refinery utilization). Official, free registered key.
3. **FRED API** — WTI spot (`DCOILWTICO`, doubles as a price cross-check), broad dollar index (`DTWEXBGS`), fed funds rate (`DFF`). Official, free registered key.
4. **CFTC COT via Socrata** — Disaggregated Futures-Only positioning for WTI (contract code `067651`, dataset `72hh-3qpy`). Official, no key.

Deliberately deferred (no reliable free source or not needed yet): full futures curve, OPEC+ numbers, China indicators, news/geopolitical feeds.

## Consequences

- Total recurring data cost for Phases 1-3 is $0; only EIA and FRED need (free) key registration.
- Yahoo Finance is unofficial and could break or be restricted; this is an accepted risk **because** the connector boundary (ADR-0008) makes replacement (Stooq, paid provider, broker data) a single-connector change. Core analytics must never depend on Yahoo-specific behavior.
- Using both `CL=F` (futures) and `DCOILWTICO` (spot) gives a built-in cross-source data quality check.
- If a deferred category later justifies a paid source (most likely news), that decision is independent of everything built on these four connectors.
