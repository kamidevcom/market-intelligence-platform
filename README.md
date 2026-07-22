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

Product definition and data architecture are complete. Phase 1 data sources are decided (all free): Yahoo Finance for WTI prices, EIA API v2 for inventories, FRED for macro, CFTC COT for positioning (see ADR-0009).

Next step: choose the tech stack and implement the Phase 1 vertical slice — data ingestion through a simple explainable market narrative.

Tech stack, database, and AI model choices are intentionally still open.
