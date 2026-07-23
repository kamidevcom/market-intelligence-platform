-- Normalized storage for the Market Intelligence Platform.
-- Model: Series / Observation / (Event, Document later) - see docs/data-architecture.md §3.
-- Revisions are first-class: observations are append-only; the "current" value of
-- (series_id, ts) is the row with the latest ingested_at.

CREATE TABLE IF NOT EXISTS series (
    series_id          TEXT PRIMARY KEY,   -- internal id, e.g. 'wti.price.close'
    asset              TEXT NOT NULL,      -- e.g. 'WTI'
    category           TEXT NOT NULL,      -- market | fundamental | macro | positioning
    source             TEXT NOT NULL,      -- yahoo | fred | eia | cftc
    source_id          TEXT,               -- provider-side identifier
    frequency          TEXT NOT NULL,      -- daily | weekly
    unit               TEXT,
    description        TEXT,
    max_staleness_days INTEGER NOT NULL    -- freshness bound for quality checks
);

CREATE TABLE IF NOT EXISTS observations (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,  -- insert order = revision order
    series_id   TEXT NOT NULL REFERENCES series(series_id),
    ts          TEXT NOT NULL,             -- observation date, ISO YYYY-MM-DD
    value       REAL NOT NULL,
    ingested_at TEXT NOT NULL,             -- UTC ISO datetime
    is_revision INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_obs_series_ts ON observations(series_id, ts);

-- Raw provider responses, append-only (re-normalization without re-fetching).
CREATE TABLE IF NOT EXISTS raw_payloads (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    source     TEXT NOT NULL,
    fetched_at TEXT NOT NULL,
    request    TEXT NOT NULL,              -- URL / parameters used
    payload    TEXT NOT NULL
);

-- Point-in-time market state snapshots; narratives are generated from these.
-- assessment_json stores the narrative assessment (bias, confidence, drivers)
-- alongside the facts so the market view's evolution is queryable history.
CREATE TABLE IF NOT EXISTS snapshots (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at      TEXT NOT NULL,
    asset           TEXT NOT NULL,
    facts_json      TEXT NOT NULL,
    assessment_json TEXT
);

-- Data quality findings are visible data, not log lines.
CREATE TABLE IF NOT EXISTS quality_issues (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    series_id  TEXT,
    issue_type TEXT NOT NULL,              -- stale | divergence | jump | gap | missing_source
    detail     TEXT NOT NULL
);

-- Curated analyst event log (Phase 4 start, ADR-0014). No news API yet.
CREATE TABLE IF NOT EXISTS events (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at  TEXT NOT NULL,
    event_date  TEXT NOT NULL,             -- ISO YYYY-MM-DD (announcement / occurrence)
    event_type  TEXT NOT NULL,             -- OPEC_DECISION | GEOPOLITICAL | ...
    asset       TEXT NOT NULL,             -- e.g. WTI
    title       TEXT NOT NULL,
    summary     TEXT NOT NULL,
    polarity    TEXT NOT NULL,             -- bullish | bearish | mixed | unclear
    importance  TEXT NOT NULL,             -- low | medium | high
    status      TEXT NOT NULL DEFAULT 'active',  -- active | resolved
    source      TEXT NOT NULL DEFAULT 'curated',
    resolved_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_events_asset_status ON events(asset, status, event_date);
