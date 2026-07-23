# Architecture Decision Records (ADRs)

Lightweight records of significant product and technical decisions. Format: Context → Decision → Consequences (see [ADR-0001](0001-record-architecture-decisions.md)).

| ID | Title | Status |
|---|---|---|
| [0001](0001-record-architecture-decisions.md) | Record architecture decisions | Accepted |
| [0002](0002-wti-as-initial-market.md) | WTI crude oil as the initial and only market | Accepted |
| [0003](0003-asset-agnostic-architecture.md) | Asset-agnostic architecture with oil-focused domain expertise | Accepted |
| [0004](0004-intelligence-over-prediction.md) | Market intelligence over signal generation and prediction | Accepted |
| [0005](0005-mmie-as-secondary-module.md) | MMIE as a decision-support module, not the platform core | Accepted |
| [0006](0006-qualitative-confidence-first.md) | Qualitative confidence scale before numeric scores | Accepted |
| [0007](0007-vertical-slice-roadmap.md) | Vertical-slice development instead of horizontal layers | Accepted |
| [0008](0008-connector-based-data-providers.md) | External data sources via independent connectors | Accepted |
| [0009](0009-phase1-data-sources.md) | Phase 1 data sources — Yahoo Finance, EIA, FRED, CFTC | Accepted |
| [0010](0010-tech-stack-phase1.md) | Phase 1 tech stack — Python + SQLite | Accepted |
| [0011](0011-opec-data-source.md) | OPEC+ production data via EIA STEO (history only) | Accepted |
| [0012](0012-market-structure-source.md) | Futures market structure via computed second-month Yahoo ticker | Accepted |
| [0013](0013-phase3-macro-sources.md) | Phase 3 macro sources — China via chinadata.live, recession via FRED | Accepted |
| [0014](0014-curated-event-log.md) | Phase 4 starts with a curated event log (not a news API) | Accepted |
| [0015](0015-scenario-engine.md) | Rule-based scenario engine and explicit contradiction detection | Accepted |

When a decision is superseded, keep the old ADR and add a new one that references it. Do not silently rewrite history.
