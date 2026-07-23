# Market Intelligence Platform

## Project Master Document & AI Development Context

**Status:** Phase 4 in progress (curated event log, ADR-0014); first Phase-6 slice delivered (scenario engine, ADR-0015)
**Primary Market:** Crude Oil — WTI (CL)
**Architecture:** Asset-Agnostic / Extensible
**Primary User:** Professional Market Analyst / Professional Trader
**Project Type:** Market Intelligence & Decision Support Platform
**Core Philosophy:** Understand the market before making decisions.
**Documentation language:** English (portfolio / company-facing)

---

# 1. Executive Summary

The Market Intelligence Platform is a professional market analysis and intelligence system designed to help users understand the current state of financial markets by combining quantitative market data, macroeconomic indicators, fundamental data, geopolitical events, news, and human-readable analytical reasoning.

The initial and primary focus of the platform is the crude oil market, particularly WTI (West Texas Intermediate).

The platform is not intended to be a simple trading signal generator.

It should not primarily answer:

> "Should I buy or sell?"

Instead, it should help answer:

> "What is happening in the market?"

> "Why is it happening?"

> "What factors are currently driving the market?"

> "What has changed recently?"

> "What scenarios are plausible from here?"

> "What evidence supports each scenario?"

> "How confident should I be in this analysis?"

The platform should transform fragmented market information into a structured and explainable view of the market.

The ultimate goal is to build a system that helps a professional analyst or trader understand the market faster, more deeply, and with better context.

---

# 2. Vision

Build a professional Market Intelligence Platform that combines quantitative data, market structure, macroeconomics, fundamentals, geopolitics, news, and analytical reasoning into one coherent system.

The long-term vision is to create a system that can continuously monitor the market, identify meaningful changes, connect events with market behavior, generate structured scenarios, explain the reasoning behind its conclusions, and provide decision support to professional users.

The platform should act as an intelligence layer between raw information and human decision-making.

It should not replace the analyst.

It should make the analyst better.

---

# 3. Mission

The mission of the platform is:

> To turn fragmented and complex market information into structured, explainable, and actionable market intelligence.

The system should help users:

1. Understand the current market regime.
2. Identify the primary drivers of the market.
3. Separate signal from noise.
4. Understand how fundamental, macroeconomic, geopolitical, and technical factors interact.
5. Detect meaningful changes in market conditions.
6. Compare bullish and bearish scenarios.
7. Understand the evidence supporting each scenario.
8. Assess uncertainty and confidence.
9. Make better-informed decisions.

---

# 4. Core Product Philosophy

The platform follows several fundamental principles.

## 4.1 Intelligence Before Prediction

The platform should not prioritize making a precise price prediction.

Markets, especially crude oil, are influenced by complex systems and unpredictable events.

The system should instead focus on:

* Current state
* Current drivers
* Recent changes
* Risk factors
* Potential scenarios
* Evidence
* Confidence
* Uncertainty

Prediction may exist as a secondary capability, but intelligence is the core.

---

## 4.2 Explainability Over Black-Box Outputs

Every major analytical conclusion should be explainable.

Instead of:

> "Bullish: 78"

The system should provide something closer to:

> Market bias is currently moderately bullish.

Supporting factors:

* US crude inventories are declining.
* Supply risk has increased due to geopolitical tensions.
* Technical structure remains bullish.
* The US dollar has weakened.

Counteracting factors:

* Chinese demand indicators remain weak.
* Global economic growth expectations have declined.

Confidence:

> Medium

The user should be able to understand why the system reached a conclusion.

---

## 4.3 Scenario-Based Thinking

The platform should not assume that the future has one deterministic outcome.

Instead, it should construct possible scenarios.

Example:

### Bullish Scenario

Potential drivers:

* Supply disruption
* OPEC+ production cuts
* Falling inventories
* Strong demand

### Bearish Scenario

Potential drivers:

* Weak Chinese demand
* Global recession risk
* Increasing US production
* Rising inventories

### Base Scenario

Potential drivers:

* Stable supply
* Moderate demand
* No major geopolitical escalation

Each scenario should include:

* Supporting evidence
* Contradicting evidence
* Probability or confidence
* Key conditions
* Potential catalysts
* Invalidating events

---

# 5. Primary Market Focus

The initial market focus is:

> Crude Oil — WTI

The project originally started as an oil-focused analytical system and later expanded toward other assets.

The project should now return to its original specialization:

> Deep expertise in oil first, generalization later.

The first version should therefore prioritize depth over breadth.

The system should understand the oil market deeply, including:

* Supply
* Demand
* Inventories
* Refining
* OPEC+
* US shale
* Global production
* Geopolitics
* Sanctions
* Shipping
* Energy infrastructure
* Chinese demand
* US economy
* Global economic conditions
* Currency effects
* Interest rates
* Market positioning
* Futures structure
* Technical market structure

---

# 6. Architecture Philosophy

Although the initial implementation focuses on WTI, the internal architecture should not be hardcoded specifically for oil.

The platform should be:

> Oil-focused in domain expertise, but asset-agnostic in architecture.

The system should conceptually operate on an abstract asset model.

For example:

```text
Asset
├── Market Data
├── Fundamental Data
├── Macro Data
├── News
├── Events
├── Sentiment
├── Positioning
└── Analysis
```

WTI becomes the first and deepest implementation.

Future assets may include:

* Brent
* Natural Gas
* Gold
* Bitcoin
* Major equities
* FX
* Other commodities

However, expanding to other assets should only happen after the oil-focused core is mature.

---

# 7. Target User

The primary user is:

> A professional market analyst or experienced trader who already understands financial markets but needs better information, context, and analytical infrastructure.

The platform is not primarily designed for:

* Beginner traders
* Users looking for simple buy/sell signals
* Gambling-style prediction
* Pure retail trading alerts

The target user wants to understand:

* What is happening?
* Why is it happening?
* What matters most?
* What changed?
* What could happen next?
* What could invalidate the current thesis?

---

# 8. Core User Questions

The platform should be designed around answering these questions.

## Market State

* What is the current state of the market?
* Is the market trending, ranging, or transitioning?
* What is the current market regime?
* How volatile is the market?

## Market Drivers

* What is currently driving price?
* Is the dominant driver supply, demand, macroeconomics, or geopolitics?
* Which factors are strengthening?
* Which factors are weakening?

## Changes

* What has changed compared to yesterday?
* What has changed compared to last week?
* Which new events are important?
* Which existing narratives have become weaker?

## Risk

* What are the biggest risks?
* What could cause the current thesis to fail?
* What events could create a major price movement?

## Scenarios

* What are the bullish scenarios?
* What are the bearish scenarios?
* What is the base case?
* What evidence supports each scenario?

## Confidence

* How strong is the evidence?
* How reliable are the underlying data sources?
* Are different data sources confirming each other?
* Where is uncertainty highest?

---

# 9. High-Level System Architecture

The platform should be conceptually divided into the following layers.

```text
                    MARKET INTELLIGENCE PLATFORM

                           USER INTERFACE
                                │
                                ▼
                    INTELLIGENCE & INSIGHT LAYER
                                │
                ┌───────────────┼───────────────┐
                │               │               │
                ▼               ▼               ▼
            Scenarios       Narratives       Risk Analysis
                │               │               │
                └───────────────┼───────────────┘
                                │
                                ▼
                       ANALYTICS ENGINE
                                │
        ┌───────────────────────┼───────────────────────┐
        │           │           │           │           │
        ▼           ▼           ▼           ▼           ▼
     Technical   Fundamental   Macro    Geopolitical  Sentiment
        │           │           │           │           │
        └───────────┴───────────┴───────────┴───────────┘
                                │
                                ▼
                       DATA PROCESSING LAYER
                                │
        ┌───────────────────────┼───────────────────────┐
        │           │           │           │           │
        ▼           ▼           ▼           ▼           ▼
      Market      EIA/FRED    News       Events      External APIs
        │
        ▼
                     DATA INGESTION LAYER
                                │
                                ▼
                         EXTERNAL SOURCES
```

---

# 10. Core Modules

## 10.1 Data Ingestion Layer

Responsible for collecting data from external sources.

Potential data categories:

* Market prices
* OHLCV
* Futures data
* Volume
* Open interest
* Inventory data
* Production data
* Demand indicators
* Economic indicators
* News
* Geopolitical events
* OPEC+ decisions
* Shipping data
* Positioning data

Each external provider should be implemented as an independent connector.

The architecture should make it possible to replace or add data providers without rewriting the entire system.

---

# 11. Data Categories

## 11.1 Market Data

Examples:

* WTI price
* Brent price
* OHLCV
* Volume
* Volatility
* Futures curve
* Open interest
* Market structure

Potential sources:

* Market APIs
* Exchange data
* Trading platforms
* Financial data providers

---

## 11.2 US Energy Data

Potential data:

* US crude inventories
* Cushing inventories
* Strategic Petroleum Reserve
* US production
* Refinery utilization
* Imports
* Exports

Primary source candidate:

* EIA

---

## 11.3 Macroeconomic Data

Potential data:

* US interest rates
* Federal Reserve policy
* Inflation
* GDP
* Employment
* Dollar index
* Global growth indicators

Potential source:

* FRED

---

## 11.4 China Demand

China is a major factor in global oil demand.

Potential data:

* Chinese PMI
* Industrial production
* GDP
* Imports
* Refinery activity
* Transportation activity
* Economic stimulus
* Property market conditions

The platform should treat China as a major demand-side component.

---

## 11.5 OPEC+

Potential data:

* Production targets
* Production cuts
* Compliance
* Official statements
* Meetings
* Policy changes

OPEC+ decisions can materially change the supply outlook.

---

## 11.6 Geopolitical Data

Potential factors:

* Middle East conflicts
* Russia-Ukraine war
* Sanctions
* Shipping disruptions
* Strait of Hormuz
* Red Sea
* Pipeline disruptions
* Major political decisions

The system should not simply detect geopolitical events.

It should attempt to understand their potential market impact.

For example:

```text
Event
    ↓
Potential Supply Impact
    ↓
Potential Demand Impact
    ↓
Expected Duration
    ↓
Market Sensitivity
    ↓
Scenario Impact
```

---

## 11.7 News

News should be treated as a dynamic information layer.

The system should identify:

* New events
* Repeated stories
* Market-moving news
* Contradictory information
* Narrative changes

The system should ideally distinguish:

> New information

from

> Old information being repeated.

---

# 12. Fundamental Analysis Engine

The fundamental engine should analyze the physical and economic drivers of oil.

Main dimensions:

```text
Supply
Demand
Inventories
Refining
Trade Flows
OPEC+
US Production
Global Production
Geopolitics
```

The system should attempt to determine:

* Is supply tightening?
* Is demand strengthening?
* Are inventories rising or falling?
* Is the market becoming more balanced or imbalanced?

The output should be a structured fundamental assessment.

---

# 13. Macro Analysis Engine

The macro engine should analyze the broader economic environment.

Important factors:

* US Dollar
* Interest rates
* Federal Reserve policy
* Inflation
* Economic growth
* Recession risk
* China growth
* Global PMI
* Financial conditions

The goal is not to assume that every macro variable directly predicts oil.

Instead, the system should determine:

> How relevant is this macro factor to the current oil market regime?

---

# 14. Technical Analysis Engine

Technical analysis should remain one component of the system.

Potential analyses:

* Trend
* Market structure
* Momentum
* Volatility
* Volume
* Support/resistance
* Breakouts
* Liquidity
* Futures structure

The technical engine should not dominate the platform.

It should complement fundamental, macro, and geopolitical analysis.

---

# 15. Geopolitical Intelligence Engine

This is expected to become one of the most important differentiating components.

Oil is heavily influenced by geopolitical events.

However, geopolitical analysis cannot be completely reduced to deterministic formulas.

Therefore, the system should combine:

* Structured event data
* Historical context
* News
* Market reaction
* Human/AI reasoning

The system should avoid pretending that geopolitical outcomes can be predicted with certainty.

Instead, it should generate:

* Potential impacts
* Scenarios
* Confidence
* Uncertainty
* Key variables to monitor

---

# 16. Intelligence Engine

The Intelligence Engine is the central conceptual component of the platform.

Its purpose is to synthesize information from all other modules.

Example:

```text
Market Data
      +
Fundamentals
      +
Macro
      +
Geopolitics
      +
News
      +
Technical Structure
      ↓
Intelligence Engine
      ↓
Market Narrative
      +
Key Drivers
      +
Scenarios
      +
Risks
      +
Confidence
```

The Intelligence Engine should answer:

> What is the market telling us right now?

---

# 17. Market Narrative

The platform should create a dynamic market narrative.

Example:

> WTI is currently experiencing a moderately bullish environment. The primary bullish drivers are declining US inventories and increased geopolitical supply risk. However, weak Chinese demand indicators and a stronger US dollar are limiting upside potential. The market remains sensitive to OPEC+ policy and Middle East developments.

The narrative should change when the underlying evidence changes.

The platform should ideally track:

```text
Previous Narrative
        ↓
New Information
        ↓
Changed Variables
        ↓
Updated Narrative
```

This allows the system to answer:

> What changed?

---

# 18. Scenario Engine

The Scenario Engine should create structured future possibilities.

Example:

```text
Scenario A — Bullish
Probability: Medium-High

Drivers:
- Supply disruption
- Falling inventories
- OPEC+ discipline

Risks:
- Weak Chinese demand

Catalysts:
- Escalation of geopolitical tensions

Invalidation:
- Significant inventory build
- OPEC+ production increase
```

The system should always include both:

* Supporting evidence
* Contradicting evidence

This prevents confirmation bias.

---

# 19. Confidence System

Every major analytical output should have a confidence assessment.

Confidence should consider:

* Data quality
* Source reliability
* Number of confirming sources
* Contradictory evidence
* Recency
* Historical reliability
* Model uncertainty

> **Decision (see ADR-0006):** Confidence starts as a qualitative scale — **Low / Medium / High** — with explicit reasons listed for and against. Numeric confidence scores (e.g. "72%") are deliberately deferred until they can be computed from a real underlying model. A precise-looking number without a statistical basis is exactly the kind of black-box output this platform is designed to avoid.

Example:

```text
Conclusion:
Bullish Supply Outlook

Confidence:
Medium-High

Why:
- Inventory data confirms tightening
- OPEC+ policy supports restriction
- Geopolitical risk increases supply uncertainty

Confidence reduced by:
- Weak demand indicators
- Uncertain duration of geopolitical risk
```

The confidence assessment should not be interpreted as a probability of price movement.

It represents confidence in the analytical conclusion.

---

# 20. Human Analyst in the Loop

The system should not attempt to fully automate human judgment.

The intended model is:

```text
Data
  ↓
Analysis
  ↓
Intelligence
  ↓
Human Interpretation
  ↓
Decision
```

The platform supports the analyst.

It does not replace the analyst.

This is especially important for:

* Geopolitics
* Political decisions
* Unexpected events
* Long-term narratives
* Complex causal relationships

---

# 21. MMIE Integration

MMIE should not define the core identity of the platform.

Instead:

> MMIE becomes one decision-support module inside the larger Market Intelligence Platform.

Conceptually:

```text
Market Intelligence Platform
│
├── Market Data
├── Fundamental Analysis
├── Macro Analysis
├── Geopolitical Intelligence
├── News Intelligence
├── Scenario Engine
├── Risk Analysis
├── Market Narrative
│
└── Decision Support Modules
       └── MMIE
```

MMIE can eventually consume data and insights generated by the platform.

This creates a clear separation:

### Market Intelligence Platform

> Understand the market.

### MMIE

> Help evaluate a trading decision based on market conditions.

This prevents the entire project from becoming just another trading signal system.

---

# 22. Future Product Evolution

The long-term platform may evolve into:

```text
Phase 1
Oil Market Intelligence

        ↓

Phase 2
Advanced Oil Analytics

        ↓

Phase 3
Decision Support

        ↓

Phase 4
Multi-Asset Intelligence

        ↓

Phase 5
Professional Market Intelligence Platform
```

Potential future markets:

* WTI
* Brent
* Natural Gas
* Gold
* Bitcoin
* Equities
* FX

The architecture should support expansion, but the initial product should remain deeply focused on oil.

---

# 23. Documentation Strategy

The project should be managed like a real professional product, not just a coding project.

> **Current approach:** This master document is the single source of truth. To avoid over-documentation before any code exists, the full `docs/` split below is deliberately **deferred** — individual documents will be extracted from this master document once there is real content to fill them. Architecture Decision Records live in `docs/adr/` from day one. The AI development context lives in `.cursor/rules/` (Cursor's native mechanism), not a separate `ai/` folder.

Target documentation structure (future):

```text
README.md

docs/
├── 00-project-charter.md
├── 01-product-requirements.md
├── 02-system-architecture.md
├── 03-market-domain-knowledge.md
├── 04-data-sources.md
├── 05-analytics-engine.md
├── 06-intelligence-engine.md
├── 07-roadmap.md
├── 08-backlog.md
├── adr/
└── 10-research-journal.md
```

---

# 24. Decision Records

Important architectural and product decisions should be documented in ADRs.

Examples:

* Why WTI is the initial market
* Why the architecture is asset-agnostic
* Why the platform is not primarily a signal generator
* Why scenario analysis is preferred over deterministic prediction
* Why MMIE is a secondary module
* Why external data sources are connector-based

This prevents future development from drifting away from the original vision.

---

# 25. Roadmap

> **Roadmap principle (see ADR-0007):** development proceeds in **vertical slices**, not horizontal layers. Instead of completing an entire data layer before any analytics exist, the first implementation phase delivers a thin end-to-end slice — from raw data all the way to a simple market narrative. Each subsequent phase deepens one dimension of that working system. This validates the architecture under real pressure early and ensures the platform produces intelligence output from the very first phase.

## Phase 0 — Product Definition

Priority: Critical

Objectives:

* Finalize product vision
* Define target user
* Define core questions
* Define system boundaries
* Define initial WTI focus
* Define success criteria
* Define documentation structure

Deliverables:

* Project Charter (this document)
* Initial Architecture
* Decision Log (ADRs)
* **Product & Data Architecture design** — exactly which WTI data is needed, source per category, update cadence, and the path from raw data to intelligence. This must be completed before Phase 1, because data availability and cost (especially for news and geopolitical data) may reorder later phases.

---

## Phase 1 — Thin Vertical Slice (Data → Narrative)

Priority: Critical

Goal: the smallest complete path from raw data to explainable market intelligence.

Scope:

* WTI price data (OHLCV) via a provider connector
* EIA weekly crude inventories via a provider connector
* Core macro context from FRED (US dollar, interest rates)
* Normalized, asset-agnostic data model
* Basic data quality checks
* A simple, explainable **market narrative** generated from these inputs (state, key drivers, what changed)

Explicitly out of scope for this phase:

* News, geopolitics, sentiment, positioning
* Scenario engine, confidence system
* Dashboard (CLI or minimal output is enough)

Deliverable: a working end-to-end system, however thin, that proves the ingestion → processing → analytics → intelligence pipeline.

---

## Phase 2 — Fundamental Depth

Priority: High

Deepen the fundamental dimension of the working slice:

* Full EIA dataset: Cushing, SPR, US production, refinery utilization, imports/exports
* OPEC+ data
* Structured supply/demand assessment feeding the narrative

Delivered beyond the original scope (analytical deepening, July 2026):

* Seasonal inventory normalization — stock direction from deviation vs the 5-year same-calendar-week norm (11-year EIA lookback)
* Futures market structure — M1−M2 calendar spread (contango/backwardation) as a first-class market signal (ADR-0012)
* Narrative history — every assessment stored with its snapshot; `mip history` and a dashboard bias-evolution timeline
* Driver ranking by a transparent strength measure; confidence reasons name agreements and conflicts explicitly

Goal:

Build a structured understanding of oil supply and demand.

---

## Phase 3 — Macro Intelligence

Priority: High

Deepen the macro dimension — **deliberately slim, China-focused**. Broad macro coverage adds noise faster than insight for oil; the phase concentrates on the few variables with first-order oil relevance:

* China demand: manufacturing PMI, monthly crude oil import values (chinadata.live — ADR-0013)
* Recession risk indicators: US 10y−2y spread, NFCI, unemployment (FRED)
* Macro relevance assessment (elevated / moderate / secondary) weighing macro vs fundamentals
* Capped macro contribution to the composite bias (same pattern as fundamentals)

Goal:

Understand the macro environment affecting oil — without burying the fundamental signal under low-relevance macro series.

**Status:** Delivered 2026-07-23.

---

## Phase 4 — News & Geopolitical Intelligence

Priority: High

**Started with a curated event log (ADR-0014), not a news API:**

* CLI: `mip event add` / `mip events` / `mip event resolve`
* Event types: OPEC_DECISION, GEOPOLITICAL, SUPPLY_SHOCK, DEMAND_SHOCK, POLICY, OTHER
* Active events surface in narrative + dashboard; high-importance events contribute at most one capped bias vote
* Daily Windows Task Scheduler job (`scripts/daily_refresh.ps1`) so bias history accumulates

Still later in this phase (open):

* News ingestion
* Event extraction / classification automation
* Event-to-market impact analysis beyond the curated polarity

Goal:

Connect real-world events with potential oil-market consequences — starting from human judgment, not opaque feeds.

---

## Phase 5 — Analytics Engine

Priority: High

Build:

* Technical analysis
* Fundamental analysis
* Macro analysis
* Supply/demand balance
* Market regime detection
* Cross-factor analysis

Goal:

Create a unified analytical layer.

---

## Phase 6 — Intelligence Engine

Priority: Critical

**First slice delivered early (ADR-0015, vertical-slice principle):**

* Rule-based scenario engine — bullish / bearish / base paths with
  evidence, catalysts, and invalidation conditions, built purely from the
  stored snapshot (`mip scenarios` + dashboard section)
* Contradiction detection as first-class structured output (core-signal
  conflicts, fundamentals vs. macro, price vs. physical balance)

Already present from earlier phases: key drivers, driver ranking,
qualitative confidence assessment.

Still open in this phase:

* Market narrative (full version)
* Deeper risk analysis

Goal:

Transform analysis into understandable market intelligence.

---

## Phase 7 — Professional Dashboard

Priority: High

Dashboard sections:

* Market Overview
* Price & Structure
* Fundamental State
* Macro Environment
* Geopolitical Risk
* News
* Key Drivers
* Scenarios
* Risks
* Confidence
* Historical Changes

---

## Phase 8 — Decision Support

Priority: Medium

Integrate:

* MMIE
* Trade setup analysis
* Risk/reward
* Market condition filters
* Decision context

MMIE remains a module rather than the platform's identity.

---

## Phase 9 — Multi-Asset Expansion

Priority: Low

Only after the oil platform is mature.

Potential assets:

* Brent
* Natural Gas
* Gold
* Bitcoin
* Equities
* FX

---

# 26. Project Success Criteria

The project should be considered successful if it can:

1. Collect reliable oil market data.
2. Combine multiple data categories.
3. Explain current market conditions.
4. Identify dominant market drivers.
5. Detect meaningful changes.
6. Present bullish and bearish scenarios.
7. Explain supporting and contradicting evidence.
8. Assess analytical confidence.
9. Track how market narratives evolve.
10. Provide useful decision support without pretending to predict the future with certainty.

---

# 27. Portfolio & Career Objective

The project is intended to demonstrate capabilities in:

* Data Engineering
* Data Analytics
* Financial Data Analysis
* Quantitative Analysis
* Market Research
* System Architecture
* Backend Engineering
* Frontend Engineering
* Data Visualization
* AI/LLM Integration
* Product Thinking
* Domain Expertise

The project should demonstrate that the developer can:

> Take a complex real-world problem, design a complete system, collect and process data, build analytical models, create explainable insights, and deliver a professional product.

Potential target industries:

* FinTech
* Investment firms
* Hedge funds
* Asset management
* Energy companies
* Commodity trading
* Financial data companies
* Market intelligence companies

---

# 28. Long-Term Principle

The project should never become a collection of random features.

Every feature must answer:

> Does this help the user understand the market better?

If not, it should not be prioritized.

The core product is not:

> More indicators.

The core product is:

> Better understanding.

---

# 29. Development Prioritization Rule

Prioritize features according to:

```text
User Value
    ×
Analytical Depth
    ×
Data Reliability
    ×
Explainability
    ×
Portfolio Value
```

Avoid prioritizing features only because they are technically interesting.

---

# 30. Current North Star

The current North Star of the project is:

> Build the deepest and most explainable market intelligence system possible for WTI crude oil, combining quantitative market data, fundamentals, macroeconomics, geopolitics, news, and structured reasoning into a single platform that helps professional users understand what is happening in the market, why it is happening, what could happen next, and how confident they should be in each scenario.

---

# 31. AI Development Context

The condensed, operational version of this document — North Star, core principles, architecture constraints, and the MMIE relationship — lives in:

`.cursor/rules/project-context.mdc`

That rule is automatically loaded into every Cursor session, so this master document does not need to be pasted as a prompt. This document remains the deep human reference; the rule file is the always-on AI context. When this document changes in a way that affects principles or architecture, the rule file must be updated to match.

## Language and portfolio use

All committed documentation, CLI/UI copy, and ADRs are maintained in **English** so this repository can be presented directly to employers and technical reviewers as the project brief.

## Open Decisions

**Decided for Phase 1** (see ADR-0009, ADR-0010): Yahoo Finance, EIA API v2, FRED, CFTC COT; Python 3.13 + SQLite; CLI + static HTML dashboard.

Still open (decide via ADR when the phase starts):

* News / geopolitical providers and methodology
* OPEC+ and China demand sources
* Full futures curve source
* Production web framework and frontend stack
* AI/LLM integration approach
* Postgres migration timing (storage is isolated in `src/mip/db.py`)

---

# END OF MASTER DOCUMENT
