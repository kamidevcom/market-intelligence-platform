"""China data connector: manufacturing PMI + crude oil import value.

Source: chinadata.live free REST API (no key) aggregating NBS PMI and GACC
customs trade for HS 270900. Third-party longevity is unverified — accepted
under the same connector-isolation rules as Yahoo (ADR-0008, ADR-0013).
"""

from __future__ import annotations

import json
from datetime import date

import requests

from ..config import SERIES
from . import ConnectorResult

SOURCE = "chinadata"
BASE = "https://chinadata.live/api/v2"
TIMEOUT = 45


def _normalize_month(period: str) -> str:
    """'YYYY-MM' or 'YYYY-MM-DD' -> ISO date (first of month for monthly)."""
    period = str(period).strip()
    if len(period) == 7:
        return f"{period}-01"
    return period[:10]


def _wanted() -> list[tuple[str, str]]:
    return [(s.source_id, s.series_id) for s in SERIES if s.source == SOURCE]


def _fetch_pmi(start_date: date) -> tuple[str, str, list[tuple[str, float]]]:
    url = f"{BASE}/data/china-pmi"
    resp = requests.get(url, timeout=TIMEOUT)
    resp.raise_for_status()
    payload = resp.text
    body = json.loads(payload)
    rows_raw = (body.get("data") or {}).get("data") or []
    rows = []
    for item in rows_raw:
        period, value = item.get("date"), item.get("value")
        if period is None or value is None:
            continue
        ts = _normalize_month(period)
        if ts < start_date.isoformat():
            continue
        rows.append((ts, float(value)))
    return f"GET {url}", payload, rows


def _fetch_crude_imports(start_date: date) -> tuple[str, str, list[tuple[str, float]]]:
    url = f"{BASE}/trade/hs/270900"
    params = {"flow": "import", "period": "all"}
    resp = requests.get(url, params=params, timeout=TIMEOUT)
    resp.raise_for_status()
    payload = resp.text
    body = json.loads(payload)
    if not body.get("success"):
        raise ValueError(f"chinadata trade API success=false: {body.get('error')}")
    rows = []
    for item in body.get("monthly") or []:
        period = item.get("month")
        value = item.get("value_usd")
        if period is None or value is None:
            continue
        ts = _normalize_month(period)
        if ts < start_date.isoformat():
            continue
        # Store as billions USD for readable chart/fact scales.
        rows.append((ts, float(value) / 1e9))
    return f"GET {url} flow=import", payload, rows


_FETCHERS = {
    "china-pmi": _fetch_pmi,
    "hs-270900-import": _fetch_crude_imports,
}


def fetch(env: dict[str, str], start_date: date) -> ConnectorResult:
    result = ConnectorResult(source=SOURCE)
    for source_id, series_id in _wanted():
        fetcher = _FETCHERS.get(source_id)
        if fetcher is None:
            result.errors.append(f"{source_id}: unknown chinadata source_id")
            continue
        try:
            request_desc, payload, rows = fetcher(start_date)
        except Exception as exc:
            result.errors.append(f"{source_id}: {exc}")
            continue
        result.raw.append((request_desc, payload))
        if not rows:
            result.errors.append(f"{source_id}: no rows on or after {start_date}")
            continue
        result.observations.extend((series_id, ts, v) for ts, v in rows)
    return result
