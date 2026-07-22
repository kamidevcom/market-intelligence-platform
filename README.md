# Market Intelligence Platform

**Status:** Concept / Pre-Development
**Primary Market:** Crude Oil — WTI (CL)
**Architecture:** Asset-Agnostic / Extensible

A professional market analysis and intelligence platform that combines quantitative market data, fundamentals, macroeconomics, geopolitics, news, and structured reasoning into one coherent, explainable view of the market.

This is **not** a trading signal generator. The platform is designed to help professional analysts and experienced traders answer:

- What is happening in the market?
- Why is it happening?
- What factors are currently driving the market?
- What has changed recently?
- What scenarios are plausible from here, and what evidence supports each one?
- How confident should we be in this analysis?

## North Star

> Build the deepest and most explainable market intelligence system possible for WTI crude oil, combining quantitative market data, fundamentals, macroeconomics, geopolitics, news, and structured reasoning into a single platform that helps professional users understand what is happening in the market, why it is happening, what could happen next, and how confident they should be in each scenario.

## Documentation

- [Project Master Document](docs/PROJECT_MASTER_DOCUMENT.md) — the single source of truth for vision, product philosophy, architecture, and roadmap.
- [Data Architecture](docs/data-architecture.md) — data inventory, sources, normalized model, quality checks, and the raw-data-to-intelligence flow.
- [Architecture Decision Records](docs/adr/) — significant decisions and their rationale.

## Current Stage

The Phase 1 vertical slice is implemented and working: four data connectors (Yahoo Finance, EIA, FRED, CFTC COT — all free, see ADR-0009) feed a normalized, revision-aware SQLite store, and a rule-based engine produces an explainable market narrative with qualitative confidence and change detection. Stack: Python 3.13 + SQLite (ADR-0010).

## Quickstart

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
copy .env.example .env    # optional: add free EIA/FRED API keys

.\.venv\Scripts\mip init         # create database, register series
.\.venv\Scripts\mip ingest      # fetch data from all connectors
.\.venv\Scripts\mip status      # freshness of every series
.\.venv\Scripts\mip narrative   # explainable WTI market state (text)
.\.venv\Scripts\mip dashboard   # full HTML panel (reports/dashboard.html)
```

The dashboard is a self-contained HTML page showing the current bias and confidence, every evidence fact with its source series, two years of charts per series, data freshness and revision counts, quality findings, and the platform's capabilities.

Without an `EIA_API_KEY`, the inventory input is missing and the narrative says so explicitly (and lowers its confidence). Without a `FRED_API_KEY`, the FRED connector falls back to the keyless CSV endpoint.

Next steps: deepen fundamentals (Phase 2 — full EIA set, OPEC+), then macro (Phase 3). Web framework, dashboard, and LLM integration remain open decisions.
