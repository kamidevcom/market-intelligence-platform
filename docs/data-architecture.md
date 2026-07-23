# Data Architecture — WTI Market Intelligence

**Status:** Accepted (Phase 1 sources decided — see ADR-0009; later-phase sources are candidates)
**Scope:** Everything between external data sources and the inputs of the Analytics/Intelligence engines.
**Last updated:** 2026-07-22

This document answers, concretely: which data the platform needs for WTI, where each item comes from, what it costs, how often it updates, how it is normalized into an asset-agnostic model, and how raw data becomes market intelligence.

Constraints inherited from ADRs:

- Every external source sits behind an independent connector (ADR-0008).
- The core data model is asset-agnostic; WTI is configuration, not a special case (ADR-0003).
- Phase 1 is a thin vertical slice: price + inventories + core macro → simple narrative (ADR-0007).

---

## 1. Data Inventory by Category

Phases refer to the roadmap in the master document. "Access" describes the real, verified access model as of July 2026.

### 1.1 Market Data (Phase 1)

| Data | Source | Access | Cost | Cadence | History |
|---|---|---|---|---|---|
| WTI front-month continuous OHLCV (`CL=F`) | Yahoo Finance via `yfinance` | Unofficial public API, no key | Free | Daily (EOD; intraday limited) | ~20+ years |
| WTI spot price, Cushing (`DCOILWTICO`) | FRED | Official API, free key | Free | Daily | 1986→ |
| Crude oil implied volatility (`^OVX`) | Yahoo Finance via `yfinance` | Unofficial public API, no key | Free | Daily | ~2007→ (Yahoo coverage varies) |
| Brent front-month (`BZ=F`) — context only | Yahoo Finance | Same as CL=F | Free | Daily | ~15 years |

Notes:

- Yahoo is unofficial and intended for personal use; acceptable for a portfolio project, but the connector boundary (ADR-0008) must make replacement trivial (Stooq, a paid provider, or broker data are drop-in alternatives).
- `DCOILWTICO` (spot) doubles as an independent cross-check against `CL=F` (front-month futures) — a built-in data quality test. Small divergence is normal; large divergence indicates a data problem.

### 1.2 Futures Term Structure & Positioning (Phase 2)

| Data | Source | Access | Cost | Cadence | History |
|---|---|---|---|---|---|
| Managed Money / Producer positioning, WTI (contract code `067651`) | CFTC COT, Disaggregated Futures-Only (Socrata dataset `72hh-3qpy`) | Official public API, **no key required** | Free | Weekly (published Friday ~15:30 ET, positions as of Tuesday) | 2006→ |

> Implementation finding (2026-07-22): `publicreporting.cftc.gov` and `cftc.gov` are unreachable from some networks (403 / DNS failure — geo-blocking; confirmed reachable through a VPN from the same machine). The connector therefore tries the official Socrata API first and falls back to a free mirror of the official CFTC files (xoomar.com), parsing the raw disaggregated column layout and validating every row against the COT open-interest identity before accepting it. `scripts/check_apis.py` tests all provider endpoints at any time.
| Open interest (total) | Included in COT rows; also on `CL=F` | Free | Free | Weekly / daily | — |
| Second-month WTI contract (`wti.price.m2_close`) | Yahoo Finance, ticker computed per run (`CL{monthCode}{yy}.NYM`) — **decided, ADR-0012** | Unofficial public API, no key | Free | Daily | Rolling series, accumulates from first ingest (bounded ≤45-day fetch window per run) |
| Full futures curve (M1–M12) | **Open decision** — no stable free source. Candidates: paid APIs, broker data | — | — | Daily | — |

Contango/backwardation is covered by the **M1−M2 calendar spread** (ADR-0012): the second-month contract ticker is computed inside the Yahoo connector with roll handling (front contract assumed rolled after the ~21st), stored as one rolling series, and the derived `market_structure` fact (spread, structure label, 20-session trend, history percentile, spot-basis detail) enters the narrative as a full market signal. Full-curve analytics remain deferred until a real curve source is justified.

### 1.3 US Energy Fundamentals (Phase 1 subset, Phase 2 full)

Source: **EIA Open Data API v2** — official, free API key, generous rate limits. Weekly Petroleum Status Report published **Wednesday ~10:30 ET** (Thursday on holiday weeks).

| Data | Series ID (route) | Phase | Status |
|---|---|---|---|
| US commercial crude stocks (excl. SPR) | `WCESTUS1` (`petroleum/stoc/wstk`) | **1** | Live |
| Cushing, OK crude stocks | `W_EPC0_SAX_YCUOK_MBBL` (`petroleum/stoc/wstk`) | 2 | Live |
| Strategic Petroleum Reserve | `WCSSTUS1` (`petroleum/stoc/wstk`) | 2 | Live |
| US crude production (weekly estimate) | `WCRFPUS2` (`petroleum/sum/sndw`) | 2 | Live |
| Refinery utilization | `WPULEUS3` (`petroleum/sum/sndw`) | 2 | Live |
| Crude imports / exports | `WCRIMUS2` / `WCREXUS2` (`petroleum/sum/sndw`) | 2 | Live |
| Gasoline & distillate stocks (demand proxy) | `WGTSTUS1` / `WDISTUS1` (`petroleum/stoc/wstk`) | 2 | Live |
| OPEC crude production (monthly, history only) | `COPR_OPEC` (`steo`) | 2 | Live (ADR-0011) |

All series IDs above were verified against the live API on 2026-07-22 (`scripts/verify_eia_series.py`). API quirks: parameters use PHP-style brackets (`facets[series][]=...`); JSON-encoded params are silently rejected with HTTP 403; the STEO route facets on `seriesId` instead of `series`; STEO contains forecast months, which are excluded at ingest so stored observations remain historical facts.

**Lookback:** EIA series are ingested with an ~11-year first-fetch window (`SOURCE_LOOKBACK_DAYS` in `config.py`) so that every weekly stock fact can be normalized against a full 5-year seasonal baseline (same-calendar-week average/min/max of prior years). Market/macro dailies keep the default 5-year window. If a series' stored history starts later than the configured lookback, the next ingest backfills it automatically (the append-only store absorbs the overlap).

### 1.4 Macro (Phase 1 subset + Phase 3 slim)

Source: **FRED API** for US macro; **chinadata.live** for China (ADR-0013).

| Data | Series ID | Cadence | Phase |
|---|---|---|---|
| Broad US dollar index | `DTWEXBGS` | Daily | **1** |
| Effective federal funds rate | `DFF` | Daily | **1** |
| 10y−2y Treasury spread | `T10Y2Y` | Daily | **3** |
| Chicago Fed financial conditions | `NFCI` | Weekly | **3** |
| US unemployment rate | `UNRATE` | Monthly | **3** |
| China manufacturing PMI | chinadata `china-pmi` | Monthly | **3** |
| China crude import value (HS 270900) | chinadata `hs-270900-import` | Monthly | **3** |

Broad FRED expansion (CPI catalogue, INDPRO, VIX as a full suite, etc.) stays out of scope by design — Phase 3 is slim and China/recession-focused.

### 1.5 China Demand (Phase 3) — decided (ADR-0013)

China manufacturing PMI and crude oil import values come from **chinadata.live** (free, no key): NBS PMI via `/api/v2/data/china-pmi`, GACC HS 270900 import totals via `/api/v2/trade/hs/270900?flow=import` (stored as USD billions). Third-party longevity is unverified; the connector is isolated so a replacement is a one-file change.

### 1.6 OPEC+ (Phase 2) — decided (ADR-0011)

Production numbers come from the **EIA STEO API** (`COPR_OPEC`, monthly, Mbbl/d) through the existing EIA connector; forecast months are excluded at ingest so only historical facts are stored. A curated OPEC+ decision/event log (meeting outcomes, quota changes) is deferred to Phase 4, when the Event model is introduced for all event types.

### 1.7 News & Geopolitical Events (Phase 4) — candidates, not decided

| Option | Free tier reality (2026) | Character |
|---|---|---|
| GDELT | Unlimited, free | Research-grade global event/news database; requires real data engineering; no clean headline feed |
| Finnhub news | 60 calls/min free | English, ticker-tagged, normalized sentiment |
| Marketaux | 100 req/day, 3 articles/req | Entity-tagged financial news, very tight free tier |
| NewsAPI.org | Dev-only free tier (24h delay, no production) | Not viable for production free |

This is the most expensive/limited data category — as anticipated, it stays in Phase 4 and does not block anything earlier. Geopolitical *event* tracking may end up as a curated, human-in-the-loop event log with news enrichment, which fits the platform philosophy (ADR-0004) anyway.

---

## 2. Decided vs. Open

**Decided now (ADR-0009):** Phase 1 runs on exactly four connectors — `yfinance` (CL=F, ^OVX), EIA API v2, FRED, CFTC COT (Socrata). All free; two require free registered keys (EIA, FRED).

**Decided since (ADR-0011, ADR-0012, ADR-0013):** OPEC production via EIA STEO (history only); market structure via a computed second-month Yahoo ticker (M1−M2 calendar spread); Phase 3 macro via chinadata.live (China PMI + crude imports) and a curated FRED recession set (`T10Y2Y`, `NFCI`, `UNRATE`).

**Open (decided at the phase that needs them):** full futures curve source, news provider, geopolitical event methodology. Also still open per the master document: web framework, frontend, LLM approach.

---

## 3. Normalized Data Model (conceptual)

The core insight: almost everything above is a **time series observation**; the rest are **events** and **documents**. Three normalized shapes cover all current and planned sources:

```text
Series (metadata)                Observation (data)
├── series_id (internal)         ├── series_id
├── asset (e.g. WTI)             ├── ts (observation time)
├── category (market |           ├── value(s) (OHLCV or single value)
│   fundamental | macro |        ├── revision_of (nullable)
│   positioning)                 └── ingested_at
├── source + source_series_id
├── frequency, unit
└── release_schedule

Event                            Document (Phase 4)
├── event_id                     ├── doc_id
├── ts, type (OPEC_DECISION,     ├── ts, source, url
│   GEOPOLITICAL, DATA_RELEASE)  ├── title, body
├── assets_affected              ├── entities, event_refs
├── payload (structured)         └── ingested_at
└── source (api | curated)
```

Rules:

- **Two layers, always:** raw responses are stored as received (append-only), then normalized into the shapes above. Normalization bugs can be fixed by re-processing raw data without re-fetching.
- **Revisions are first-class.** EIA and FRED revise history. An observation is never overwritten; a revised value is a new observation pointing at what it replaces. "What did we know last Tuesday?" must stay answerable — narratives are built from point-in-time knowledge.
- **Asset-agnostic by construction:** nothing above mentions oil. WTI is a row in an `assets` table and a set of series mappings in connector config.

---

## 4. From Raw Data to Intelligence

```mermaid
flowchart TD
    subgraph sources [External Sources]
        yahoo[Yahoo Finance]
        eia[EIA API v2]
        fred[FRED API]
        cftc[CFTC COT]
    end

    subgraph ingestion [Ingestion — one connector per source]
        conn[Connectors: fetch, retry, rate-limit, store raw]
    end

    subgraph processing [Processing]
        norm[Normalize to Series/Observation/Event]
        quality[Data quality checks]
        derived[Derived series: returns, volatility, inventory deltas, positioning percentiles]
    end

    subgraph intelligence [Intelligence Inputs]
        state[Market state snapshot]
        changes[Change detection vs prior snapshot]
        narrative[Explainable market narrative]
    end

    yahoo --> conn
    eia --> conn
    fred --> conn
    cftc --> conn
    conn --> norm --> quality --> derived
    derived --> state --> changes --> narrative
```

The narrative is built from a **market state snapshot**: for each input, a derived fact with its value, direction, and magnitude vs. history. Stock facts are **seasonally normalized** — direction comes from the deviation vs. the same-calendar-week 5-year average, not the raw weekly delta (a draw in draw season is not news; the deviation from the seasonal norm is). Futures structure (M1−M2 spread) is a first-class market signal. The narrative generator (rule-based first; LLM optional later) consumes only the snapshot plus the previous snapshot — which is what makes "what changed?" answerable and every claim traceable to a series and timestamp. Each assessment (bias, ranked drivers, confidence with reasons) is stored with its snapshot, so the evolution of the market view is itself queryable history (`mip history`, dashboard bias-evolution timeline).

---

## 5. Update Cadence & Scheduling

| Job | When (ET) | Why |
|---|---|---|
| Prices (`CL=F`, `^OVX`, FRED dailies) | Daily, after US settlement (~18:00) | EOD completeness |
| EIA weekly petroleum data | Wednesday 11:00 (retry hourly until data present; Thursday on holiday weeks) | WPSR release ~10:30 |
| CFTC COT | Friday 16:00 (retry until new report week appears) | Release ~15:30 |
| FRED monthly series | Daily check, cheap no-op when unchanged | Release dates vary per series |
| Narrative snapshot | Daily after price job; extra run after EIA job | The two events that change the picture |

Scheduling principle: jobs are idempotent pulls ("fetch everything newer than what I have"), so missed runs self-heal on the next run. No streaming, no queues — cron-grade scheduling is sufficient for these frequencies (avoid overengineering, master doc §7).

---

## 6. Data Quality Checks (Phase 1 minimum)

1. **Freshness:** each series has a max-staleness bound from its release schedule; stale series are flagged and excluded from "current state" claims (the narrative must say "inventory data is one week stale" rather than silently using it).
2. **Cross-source sanity:** `CL=F` close vs. `DCOILWTICO` within tolerance; large divergence quarantines the price point.
3. **Range/jump checks:** values outside historical percentile bounds or impossible jumps are quarantined for review, not dropped.
4. **Completeness:** expected trading days present; gaps logged.
5. **Revision tracking:** revised values recorded as revisions (Section 3), never silent overwrites.

Every check failure is visible data, not a silent log line — data reliability is a first-class product concern (master doc §19, ADR-0004).

---

## 7. Cost Summary

Total recurring cost of the decided Phase 1-3 stack: **$0**. EIA and FRED require free registered API keys; CFTC and Yahoo need none. The first data category likely to justify spend is news (Phase 4), and the connector architecture keeps that decision independent of everything built before it.
