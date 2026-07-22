"""EIA Open Data API v2 connector: weekly US petroleum data + monthly STEO.

Requires a free EIA_API_KEY; without it the connector reports itself as
skipped and the narrative flags the missing fundamental data.

Series registry encodes `route:seriesId` (e.g. "petroleum/stoc/wstk:WCESTUS1"),
verified against the live API with scripts/verify_eia_series.py.

API quirks:
- Parameters must be PHP-style bracketed query params; JSON-encoded parameters
  are silently rejected (403).
- Weekly petroleum routes facet on `series`; the STEO route facets on `seriesId`.
- STEO is a forecast product: it contains future months. We ingest history only
  (periods up to the previous month) so observations remain facts, never
  forecasts (ADR-0011).
"""

from __future__ import annotations

import json
from datetime import date

import requests

from ..config import SERIES
from . import ConnectorResult

SOURCE = "eia"
BASE_URL = "https://api.eia.gov/v2"
TIMEOUT = 30
PAGE = 5000


def _wanted() -> list[tuple[str, str, str, str]]:
    """(route, eia_series_id, frequency, internal_series_id) from the registry."""
    out = []
    for s in SERIES:
        if s.source != SOURCE:
            continue
        route, _, eia_id = s.source_id.partition(":")
        out.append((route, eia_id, s.frequency, s.series_id))
    return out


def _normalize_period(period: str) -> str:
    """EIA periods: weekly 'YYYY-MM-DD', monthly 'YYYY-MM' -> ISO date."""
    return f"{period}-01" if len(period) == 7 else period


def fetch(env: dict[str, str], start_date: date) -> ConnectorResult:
    result = ConnectorResult(source=SOURCE)
    api_key = env.get("EIA_API_KEY", "").strip()
    if not api_key:
        result.skipped_reason = "EIA_API_KEY not set (free key: https://www.eia.gov/opendata/)"
        return result

    history_cutoff = date.today().replace(day=1).isoformat()  # exclude STEO forecast months

    for route, eia_id, frequency, series_id in _wanted():
        is_steo = route == "steo"
        facet_key = "facets[seriesId][]" if is_steo else "facets[series][]"
        params = [
            ("api_key", api_key),
            ("data[0]", "value"),
            (facet_key, eia_id),
            ("start", start_date.isoformat()[:7] if is_steo else start_date.isoformat()),
            ("sort[0][column]", "period"),
            ("sort[0][direction]", "asc"),
            ("length", str(PAGE)),
        ]
        if not is_steo:
            params.insert(1, ("frequency", frequency))
        url = f"{BASE_URL}/{route}/data/"
        try:
            resp = requests.get(url, params=params, timeout=TIMEOUT)
            resp.raise_for_status()
            payload = resp.text
            rows = json.loads(payload).get("response", {}).get("data", [])
        except Exception as exc:
            result.errors.append(f"{eia_id}: {exc}")
            continue
        result.raw.append((f"GET {url} series={eia_id} start={start_date}", payload))
        n = 0
        for row in rows:
            value, period = row.get("value"), row.get("period")
            if value is None or period is None:
                continue
            ts = _normalize_period(str(period))
            if is_steo and ts >= history_cutoff:
                continue  # forecast month - not a fact
            result.observations.append((series_id, ts, float(value)))
            n += 1
        if not n:
            result.errors.append(f"{eia_id}: no usable rows returned (verify series id)")
    return result
