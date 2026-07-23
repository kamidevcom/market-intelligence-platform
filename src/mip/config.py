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
    source: str          # yahoo | fred | eia | cftc | chinadata
    source_id: str
    frequency: str       # daily | weekly | monthly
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
    # Second-month WTI contract, ticker computed per run (CL{code}{yy}.NYM).
    # Rolling series accumulates forward from first ingest - see ADR-0012.
    SeriesDef("wti.price.m2_close", ASSET, "market", "yahoo", "CL_M2:Close",
              "daily", "USD/bbl", "WTI second-month contract close (rolling)", 6),
    # -- Cross-check + macro (FRED) ---------------------------------------
    # DCOILWTICO publishes with roughly a one-week lag; bound reflects that.
    SeriesDef("wti.price.spot", ASSET, "market", "fred", "DCOILWTICO",
              "daily", "USD/bbl", "WTI spot price, Cushing (cross-check vs futures)", 14),
    SeriesDef("macro.usd.broad", ASSET, "macro", "fred", "DTWEXBGS",
              "daily", "index", "Broad US dollar index", 8),
    SeriesDef("macro.rates.fedfunds", ASSET, "macro", "fred", "DFF",
              "daily", "percent", "Effective federal funds rate", 8),
    # Phase 3 recession-risk set (ADR-0013) — curated, not the full FRED catalogue.
    SeriesDef("macro.rates.t10y2y", ASSET, "macro", "fred", "T10Y2Y",
              "daily", "percent", "10-year minus 2-year Treasury yield spread", 8),
    SeriesDef("macro.financial.nfci", ASSET, "macro", "fred", "NFCI",
              "weekly", "index", "Chicago Fed National Financial Conditions Index", 14),
    SeriesDef("macro.labor.unrate", ASSET, "macro", "fred", "UNRATE",
              "monthly", "percent", "US civilian unemployment rate", 75),
    # -- China demand (chinadata.live; ADR-0013) -------------------------------
    SeriesDef("macro.china.pmi", ASSET, "macro", "chinadata", "china-pmi",
              "monthly", "index", "China manufacturing PMI (NBS via chinadata.live)", 75),
    SeriesDef("macro.china.crude_imports", ASSET, "macro", "chinadata", "hs-270900-import",
              "monthly", "bln USD", "China crude oil import value (GACC HS 270900, USD bn)", 100),
    # -- Fundamentals (EIA) ------------------------------------------------
    # source_id encodes "route:seriesId" within the EIA API v2 tree.
    # Series IDs verified against the live API on 2026-07-22
    # (scripts/verify_eia_series.py).
    SeriesDef("wti.inventory.us_commercial", ASSET, "fundamental", "eia",
              "petroleum/stoc/wstk:WCESTUS1",
              "weekly", "kbbl", "US commercial crude stocks excl. SPR", 12),
    SeriesDef("wti.inventory.cushing", ASSET, "fundamental", "eia",
              "petroleum/stoc/wstk:W_EPC0_SAX_YCUOK_MBBL",
              "weekly", "kbbl", "Cushing, OK crude stocks (WTI delivery point)", 12),
    SeriesDef("wti.inventory.spr", ASSET, "fundamental", "eia",
              "petroleum/stoc/wstk:WCSSTUS1",
              "weekly", "kbbl", "US Strategic Petroleum Reserve crude stocks", 12),
    SeriesDef("wti.inventory.gasoline", ASSET, "fundamental", "eia",
              "petroleum/stoc/wstk:WGTSTUS1",
              "weekly", "kbbl", "US total motor gasoline stocks (demand proxy)", 12),
    SeriesDef("wti.inventory.distillate", ASSET, "fundamental", "eia",
              "petroleum/stoc/wstk:WDISTUS1",
              "weekly", "kbbl", "US distillate fuel oil stocks (demand proxy)", 12),
    SeriesDef("wti.supply.us_production", ASSET, "fundamental", "eia",
              "petroleum/sum/sndw:WCRFPUS2",
              "weekly", "kbbl/d", "US crude oil field production (weekly estimate)", 12),
    SeriesDef("wti.supply.refinery_util", ASSET, "fundamental", "eia",
              "petroleum/sum/sndw:WPULEUS3",
              "weekly", "percent", "US refinery percent utilization", 12),
    SeriesDef("wti.trade.imports", ASSET, "fundamental", "eia",
              "petroleum/sum/sndw:WCRIMUS2",
              "weekly", "kbbl/d", "US crude oil imports", 12),
    SeriesDef("wti.trade.exports", ASSET, "fundamental", "eia",
              "petroleum/sum/sndw:WCREXUS2",
              "weekly", "kbbl/d", "US crude oil exports", 12),
    # OPEC production from EIA STEO (monthly; forecast months excluded at
    # ingest - see ADR-0011).
    SeriesDef("wti.supply.opec_production", ASSET, "fundamental", "eia",
              "steo:COPR_OPEC",
              "monthly", "mbbl/d", "OPEC crude oil production (EIA STEO, history only)", 75),
    # -- Positioning (CFTC COT) --------------------------------------------
    SeriesDef("wti.positioning.mm_net", ASSET, "positioning", "cftc", "067651:mm_net",
              "weekly", "contracts", "Managed money net position, WTI (disagg futures-only)", 13),
    SeriesDef("wti.positioning.open_interest", ASSET, "positioning", "cftc", "067651:oi",
              "weekly", "contracts", "Total open interest, WTI (disagg futures-only)", 13),
]

SERIES_BY_ID: dict[str, SeriesDef] = {s.series_id: s for s in SERIES}

# History needed for percentile context (2y) with margin.
DEFAULT_LOOKBACK_DAYS = 5 * 365
# Seasonal analysis compares against 5 prior years, so weekly fundamental
# series need deeper history than daily market data.
SOURCE_LOOKBACK_DAYS: dict[str, int] = {
    "eia": 11 * 365,
}
# Re-fetch overlap so provider revisions of recent history are captured.
REFETCH_OVERLAP_DAYS = 30


def lookback_days(source: str) -> int:
    return SOURCE_LOOKBACK_DAYS.get(source, DEFAULT_LOOKBACK_DAYS)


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
