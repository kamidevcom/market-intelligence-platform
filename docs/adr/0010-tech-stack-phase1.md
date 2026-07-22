# ADR-0010: Phase 1 Tech Stack — Python + SQLite

**Status:** Accepted
**Date:** 2026-07-22

## Context

Phase 1 (ADR-0007) needs: four HTTP/CSV connectors, time-series storage with revision tracking, derived analytics (returns, volatility, percentiles), and a rule-based narrative with a CLI output. No web UI, no concurrency, no streaming. The stack must serve the portfolio goals (data engineering, analytics) and avoid overengineering (master doc §7 of the Cursor principles).

## Decision

- **Language: Python 3.13.** The natural language for data ingestion and analytics; best library ecosystem for this domain (`pandas`, `yfinance`); directly demonstrates the data-engineering/analytics skills the portfolio targets.
- **Storage: SQLite** (stdlib `sqlite3`, schema in plain SQL). File-based, zero infrastructure, fully sufficient for daily/weekly series volumes. Raw payloads and normalized observations both live here.
- **Dependencies: minimal** — `yfinance`, `requests`, `pandas`. CLI via stdlib `argparse`. No ORM, no scheduler framework (jobs are idempotent pulls; any cron-grade trigger works).
- **Layout:** `src/mip/` package (`mip` = Market Intelligence Platform), installed editable via `pyproject.toml`.

## Consequences

- Anyone can clone and run the slice with `pip install -e .` and zero external services; EIA/FRED keys are optional enhancements, not prerequisites (Yahoo and CFTC are keyless; FRED has a keyless CSV fallback).
- **PostgreSQL (e.g. Neon) is the planned upgrade path** when a dashboard/API needs concurrent access (Phase 7). The storage module is the single place that talks SQL, so the migration is contained; SQL is written to portable subset where practical.
- Backend web framework, frontend stack, and LLM integration remain open decisions for later phases.
