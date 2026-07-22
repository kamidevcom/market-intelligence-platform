"""EIA Open Data API v2 connector: weekly US petroleum data.

Requires a free EIA_API_KEY; without it the connector reports itself as
skipped and the narrative flags the missing fundamental data.

API quirk (verified against community reports): parameters must be PHP-style
bracketed query params; JSON-encoded parameters are silently rejected (403).
"""

from __future__ import annotations

import json
from datetime import date

import requests

from ..config import SERIES
from . import ConnectorResult

SOURCE = "eia"
URL = "https://api.eia.gov/v2/petroleum/stoc/wstk/data/"
TIMEOUT = 30
PAGE = 5000


def _wanted() -> dict[str, str]:
    return {s.source_id: s.series_id for s in SERIES if s.source == SOURCE}


def fetch(env: dict[str, str], start_date: date) -> ConnectorResult:
    result = ConnectorResult(source=SOURCE)
    api_key = env.get("EIA_API_KEY", "").strip()
    if not api_key:
        result.skipped_reason = "EIA_API_KEY not set (free key: https://www.eia.gov/opendata/)"
        return result

    for eia_id, series_id in _wanted().items():
        params = [
            ("api_key", api_key),
            ("frequency", "weekly"),
            ("data[0]", "value"),
            ("facets[series][]", eia_id),
            ("start", start_date.isoformat()),
            ("sort[0][column]", "period"),
            ("sort[0][direction]", "asc"),
            ("length", str(PAGE)),
        ]
        try:
            resp = requests.get(URL, params=params, timeout=TIMEOUT)
            resp.raise_for_status()
            payload = resp.text
            data = json.loads(payload)
            rows = data.get("response", {}).get("data", [])
        except Exception as exc:
            result.errors.append(f"{eia_id}: {exc}")
            continue
        result.raw.append((f"GET {URL} series={eia_id} start={start_date}", payload))
        for row in rows:
            value = row.get("value")
            period = row.get("period")
            if value is None or period is None:
                continue
            result.observations.append((series_id, str(period), float(value)))
        if not rows:
            result.errors.append(f"{eia_id}: no rows returned (verify series id)")
    return result
