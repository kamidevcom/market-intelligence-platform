# Market Intelligence Platform

**Status:** Phase 3 delivered (slim China-focused macro + recession risk)  
**Primary market:** Crude Oil — WTI (CL)  
**Architecture:** Oil-focused domain expertise, asset-agnostic core  
**Stack:** Python 3.13 · SQLite · CLI + static HTML dashboard  

A professional **market intelligence and decision-support** system for WTI crude oil. It turns fragmented market, fundamental, macro, and positioning data into an **explainable** view of the market — not a trading signal generator.

> **What is happening?** · **Why?** · **What changed?** · **What are the scenarios?** · **How confident should we be?**

---

## Why this project exists

Most retail tools answer “buy or sell?” with opaque scores. Oil markets are driven by inventories, OPEC+ policy, the dollar, rates, geopolitics, and positioning — and those inputs often conflict.

This platform is built for **professional analysts and experienced traders** who already understand markets but need better structure, evidence, and context. It is intended as a serious portfolio piece demonstrating:

| Capability | How it shows up here |
|---|---|
| Data engineering | Connector-based ingestion, raw payload archive, revision-aware storage |
| Analytics | Derived facts, percentiles, regime-style price structure |
| Product thinking | Intelligence-before-prediction, scenarios, human-in-the-loop |
| System architecture | Asset-agnostic model, ADRs, vertical-slice delivery |
| Explainability | Every claim traces to a series + observation date |

Target industries: FinTech, energy, commodity trading, asset management, financial data / market intelligence firms.

---

## What the platform delivers today (Phases 1–2)

End-to-end path: **ingest → normalize → quality checks → market-state snapshot → narrative → HTML panel**.

| Layer | Implementation |
|---|---|
| Market data | WTI front-month OHLCV (`CL=F`), oil implied vol (`^OVX`), second-month contract (computed ticker, ADR-0012) via Yahoo Finance |
| Market structure | M1−M2 calendar spread → contango/backwardation fact with trend, history percentile, and spot-basis detail |
| Fundamentals | Full EIA weekly set: commercial crude, Cushing, SPR, gasoline/distillate stocks, US production, refinery utilization, imports/exports — plus monthly OPEC production (EIA STEO, history only) |
| Seasonal analytics | Stock levels normalized against 5-year same-calendar-week averages/ranges (11-year EIA lookback); direction comes from seasonal deviation, not raw weekly deltas |
| Macro | Broad USD, fed funds; Phase 3: China PMI + China crude import value (chinadata.live), US 10y−2y curve, NFCI, unemployment (FRED); capped macro contribution + macro-relevance label |
| Positioning | CFTC COT managed-money net + open interest (official API + validated mirror fallback) |
| Storage | SQLite: append-only observations, revision flags, raw payloads, snapshots **with their assessments** (bias history is queryable data) |
| Intelligence | Rule-based bias with supporting **and** counteracting evidence, ranked by a transparent strength measure (percentile extremity / seasonal deviation); structured supply/demand balance (tightening / loosening / mixed) with capped contribution to the composite; qualitative confidence (Low–High) with explicit reasons incl. named signal conflicts; change detection vs prior snapshot |
| History | `mip history`: how bias / confidence / balance evolved, with the direction flips that drove each transition |
| UI | CLI (`mip narrative`, `mip history`) + self-contained HTML dashboards (`mip dashboard` → English + Persian titles) with Market Overview, ranked drivers, bias-evolution timeline, and 5-year seasonal bands on inventory charts |

**Deliberately deferred:** news/geopolitics, full futures curve (M1−M12), OPEC+ meeting-event log, multi-asset expansion, LLM narrative generation, production web framework.

---

## Architecture (conceptual)

```text
External sources (Yahoo · EIA · FRED · CFTC)
        │
        ▼
 Independent connectors  ──►  raw payloads (append-only)
        │
        ▼
 Normalized Series / Observation model  (asset-agnostic)
        │
        ▼
 Quality checks (freshness · divergence · jumps)
        │
        ▼
 Market-state snapshot (traceable facts)
        │
        ▼
 Narrative engine  ──►  CLI text + HTML dashboard
```

Design rules are recorded as ADRs (asset-agnostic core, connector providers, intelligence over prediction, MMIE as a secondary module, qualitative confidence first, vertical-slice roadmap).

---

## Repository structure

```text
market-intelligence-platform/
├── README.md                          ← this file (entry point for reviewers)
├── docs/
│   ├── README.md                      ← documentation map
│   ├── PROJECT_MASTER_DOCUMENT.md     ← vision, product, roadmap (master reference)
│   ├── data-architecture.md           ← sources, model, cadence, quality
│   └── adr/                           ← architecture decision records
├── src/mip/                           ← Python package (Market Intelligence Platform)
│   ├── connectors/                    ← one module per external provider
│   ├── db.py · schema.sql             ← storage (Postgres migration path isolated here)
│   ├── quality.py · snapshot.py       ← checks + derived facts
│   ├── analytics.py                   ← pure math: seasonal context, calendar spread
│   ├── narrative.py · dashboard.py    ← explainable output
│   └── cli.py                         ← mip init | ingest | status | narrative | history | dashboard
├── tests/                             ← unit tests (no network required for core logic)
├── scripts/check_apis.py              ← provider connectivity smoke test
└── .env.example                       ← free API keys (never commit .env)
```

---

## Quickstart

**Requirements:** Python 3.12+ (3.13 recommended), internet access for ingest.

```powershell
git clone https://github.com/kamidevcom/market-intelligence-platform.git
cd market-intelligence-platform

py -3.13 -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
copy .env.example .env
# Edit .env: set EIA_API_KEY (free at https://www.eia.gov/opendata/)
# FRED_API_KEY is optional (CSV fallback works without it)

.\.venv\Scripts\mip init
.\.venv\Scripts\mip ingest
.\.venv\Scripts\mip status
.\.venv\Scripts\mip narrative
.\.venv\Scripts\mip dashboard
```

On Linux/macOS, activate the venv and run `mip …` the same way after `pip install -e ".[dev]"`.

| Command | Purpose |
|---|---|
| `mip init` | Create DB and register series definitions |
| `mip ingest` | Fetch / update all connectors (idempotent) |
| `mip status` | Per-series freshness |
| `mip narrative` | Print explainable market state to the terminal |
| `mip history` | Chronological bias / confidence / balance evolution with transition reasons |
| `mip dashboard` | Write `reports/dashboard.html` (EN) and `reports/dashboard-fa.html` (FA titles); optional `--lang en\|fa\|both` |

---

## Documentation map

| Document | Audience | Contents |
|---|---|---|
| [docs/README.md](docs/README.md) | Reviewers | Index of all project documents |
| [docs/PROJECT_MASTER_DOCUMENT.md](docs/PROJECT_MASTER_DOCUMENT.md) | Product / hiring managers | Vision, philosophy, modules, roadmap, success criteria |
| [docs/data-architecture.md](docs/data-architecture.md) | Engineers | Data inventory, providers, normalized model, quality, scheduling |
| [docs/adr/](docs/adr/) | Engineers / architects | Why each major decision was made |
| `.cursor/rules/project-context.mdc` | AI-assisted development | Always-on engineering constraints aligned with the master document |

Everything in this repository is written in **English** so it can be used directly as project documentation for technical interviews and company reviews.

---

## Design principles (non-negotiable)

1. **Explainability first** — no black-box scores; supporting and contradicting evidence on every major conclusion.
2. **Scenario-based thinking** — not a single deterministic forecast (full scenario engine is later phases; Phase 1 establishes the evidence discipline).
3. **Qualitative confidence** — Low / Medium / High with listed reasons (ADR-0006); not a fake price probability.
4. **Human in the loop** — the system supports analysts; it does not replace judgment.
5. **Oil depth first, asset-agnostic architecture** — WTI is configuration, not a hardcoded special case.
6. **Connector-based providers** — replace Yahoo/EIA/FRED/CFTC without rewriting the core.
7. **Vertical slices** — ship thin end-to-end value, then deepen (ADR-0007).

---

## Roadmap (summary)

| Phase | Focus | Status |
|---|---|---|
| 0 | Product definition + data architecture | Done |
| 1 | Vertical slice: data → narrative → dashboard | Done |
| 2 | Fundamental depth (full EIA, OPEC+) + analytical deepening (seasonality, market structure, bias history, driver ranking) | Done |
| 3 | Macro depth — slim, China-focused (PMI, crude imports, recession indicators) | **Done** |
| 4 | News & geopolitical intelligence | Next |
| 4 | News & geopolitical intelligence | Planned |
| 5–6 | Unified analytics + full intelligence engine | Planned |
| 7 | Professional web dashboard | Planned |
| 8 | Decision-support module (MMIE) | Planned |
| 9 | Multi-asset expansion | Later |

Full detail: [Project Master Document §25](docs/PROJECT_MASTER_DOCUMENT.md).

---

## Tests

```powershell
.\.venv\Scripts\python -m pytest tests -q
```

Core narrative assessment, driver ranking, seasonal math, calendar-spread analytics, change detection, snapshot history, schema migration, and revision-aware storage are covered without live network calls.

---

## Disclaimer

This software produces **analytical state descriptions**, not investment advice or trade recommendations. Data providers (Yahoo Finance, EIA, FRED, CFTC and mirrors) have their own terms of use; this project is intended for research, education, and portfolio demonstration.

---

## License

MIT — see [LICENSE](LICENSE).
