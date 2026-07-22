# Documentation

This folder is the **project documentation pack** for the Market Intelligence Platform. All documents are in English and are intended for use as a portfolio / company-facing technical brief as well as an internal engineering reference.

## Start here

| Document | Purpose |
|---|---|
| [../README.md](../README.md) | Public entry point: what the product is, what Phase 1 delivers, how to run it |
| [PROJECT_MASTER_DOCUMENT.md](PROJECT_MASTER_DOCUMENT.md) | Single source of truth for vision, philosophy, architecture, roadmap, and success criteria |
| [data-architecture.md](data-architecture.md) | Concrete data inventory, providers, normalized model, quality rules, and update cadence |
| [adr/README.md](adr/README.md) | Index of Architecture Decision Records |

## How to read this as a hiring / company reviewer

1. **Product intent** — Master document §§1–8 and §30 (North Star).  
2. **Engineering judgment** — ADRs 0002–0010 (especially intelligence-over-prediction, connectors, vertical slices, tech stack).  
3. **Data reality** — Data architecture (free Phase 1–3 stack; deferred news/geopolitics with rationale).  
4. **Working software** — Clone the repo, run Quickstart in the root README, open `mip dashboard`.

## Language policy

All committed project documentation, UI copy, CLI messages, ADR content, and code comments intended for reviewers must remain in **English**. Local secrets (`.env`) are never committed.
