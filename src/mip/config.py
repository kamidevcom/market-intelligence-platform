"""Asset and series configuration.

The core is asset-agnostic (ADR-0003): WTI exists only as configuration here.
Adding an asset or a series means adding entries to this registry, not
changing the pipeline.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class SeriesDef:
    series_id: str
    asset: str
    category: str        # market | fundamental | macro | positioning
    source: str          # yahoo | fred | eia | cftc
    source_id: str
    frequency: str       # daily | weekly
    unit: str
    description: str
    max_staleness_days: int


ASSET = "WTI"

SERIES: list[SeriesDef] = [
    # -- Market data (Yahoo Finance) --------------------------------------
    SeriesDef("wti.price.open", ASSET, "market", "yahoo", "CL=F:Open",
              "daily", "USD/bbl", "WTI front-month continuous, open", 6),
    SeriesDef("wti.price.high", ASSET, "market", "yahoo", "CL=F:High",
              "daily", "USD/bbl", "WTI front-month continuous, high", 6),
    SeriesDef("wti.price.low", ASSET, "market", "yahoo", "CL=F:Low",
              "daily", "USD/bbl", "WTI front-month continuous, low", 6),
    SeriesDef("wti.price.close", ASSET, "market", "yahoo", "CL=F:Close",
              "daily", "USD/bbl", "WTI front-month continuous, close", 6),
    SeriesDef("wti.price.volume", ASSET, "market", "yahoo", "CL=F:Volume",
              "daily", "contracts", "WTI front-month continuous, volume", 6),
    SeriesDef("wti.vol.ovx", ASSET, "market", "yahoo", "^OVX:Close",
              "daily", "index", "CBOE crude oil implied volatility index", 8),
    # -- Cross-check + macro (FRED) ---------------------------------------
    # DCOILWTICO publishes with roughly a one-week lag; bound reflects that.
    SeriesDef("wti.price.spot", ASSET, "market", "fred", "DCOILWTICO",
              "daily", "USD/bbl", "WTI spot price, Cushing (cross-check vs futures)", 14),
    SeriesDef("macro.usd.broad", ASSET, "macro", "fred", "DTWEXBGS",
              "daily", "index", "Broad US dollar index", 8),
    SeriesDef("macro.rates.fedfunds", ASSET, "macro", "fred", "DFF",
              "daily", "percent", "Effective federal funds rate", 8),
    # -- Fundamentals (EIA) ------------------------------------------------
    SeriesDef("wti.inventory.us_commercial", ASSET, "fundamental", "eia", "WCESTUS1",
              "weekly", "kbbl", "US commercial crude stocks excl. SPR", 12),
    # -- Positioning (CFTC COT) --------------------------------------------
    SeriesDef("wti.positioning.mm_net", ASSET, "positioning", "cftc", "067651:mm_net",
              "weekly", "contracts", "Managed money net position, WTI (disagg futures-only)", 13),
    SeriesDef("wti.positioning.open_interest", ASSET, "positioning", "cftc", "067651:oi",
              "weekly", "contracts", "Total open interest, WTI (disagg futures-only)", 13),
]

SERIES_BY_ID: dict[str, SeriesDef] = {s.series_id: s for s in SERIES}

# History needed for percentile context (2y) with margin.
DEFAULT_LOOKBACK_DAYS = 5 * 365
# Re-fetch overlap so provider revisions of recent history are captured.
REFETCH_OVERLAP_DAYS = 30


def default_db_path() -> Path:
    env = os.environ.get("MIP_DB")
    if env:
        return Path(env)
    return Path.cwd() / "data" / "mip.db"


def load_env() -> dict[str, str]:
    """os.environ merged with a .env file in the working directory (if any)."""
    env = dict(os.environ)
    dotenv = Path.cwd() / ".env"
    if dotenv.exists():
        for line in dotenv.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key, value = key.strip(), value.strip()
            if key and key not in os.environ:
                env[key] = value
    return env
