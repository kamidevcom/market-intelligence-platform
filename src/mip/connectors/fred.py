"""FRED connector: WTI spot (cross-check), dollar index, fed funds rate.

Uses the official API when FRED_API_KEY is set; otherwise falls back to the
keyless fredgraph.csv endpoint (same data, no registration required).
"""

from __future__ import annotations

import csv
import io
import json
from datetime import date

import requests

from ..config import SERIES
from . import ConnectorResult

SOURCE = "fred"
API_URL = "https://api.stlouisfed.org/fred/series/observations"
CSV_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv"
TIMEOUT = 30


def _wanted() -> dict[str, str]:
    return {s.source_id: s.series_id for s in SERIES if s.source == SOURCE}


def _fetch_api(fred_id: str, api_key: str, start_date: date) -> tuple[str, str, list[tuple[str, float]]]:
    params = {
        "series_id": fred_id, "api_key": api_key, "file_type": "json",
        "observation_start": start_date.isoformat(),
    }
    resp = requests.get(API_URL, params=params, timeout=TIMEOUT)
    resp.raise_for_status()
    payload = resp.text
    request_desc = f"GET {API_URL} series_id={fred_id} start={start_date}"
    rows = []
    for o in json.loads(payload).get("observations", []):
        if o["value"] in (".", "", None):
            continue
        rows.append((o["date"], float(o["value"])))
    return request_desc, payload, rows


def _fetch_csv(fred_id: str, start_date: date) -> tuple[str, str, list[tuple[str, float]]]:
    params = {"id": fred_id, "cosd": start_date.isoformat()}
    resp = requests.get(CSV_URL, params=params, timeout=TIMEOUT)
    resp.raise_for_status()
    payload = resp.text
    request_desc = f"GET {CSV_URL} id={fred_id} cosd={start_date}"
    rows = []
    reader = csv.reader(io.StringIO(payload))
    header = next(reader, None)
    if header is None or len(header) < 2:
        raise ValueError(f"unexpected CSV shape for {fred_id}")
    for line in reader:
        if len(line) < 2 or line[1] in (".", ""):
            continue
        rows.append((line[0], float(line[1])))
    return request_desc, payload, rows


def fetch(env: dict[str, str], start_date: date) -> ConnectorResult:
    result = ConnectorResult(source=SOURCE)
    api_key = env.get("FRED_API_KEY", "").strip()
    for fred_id, series_id in _wanted().items():
        try:
            if api_key:
                request_desc, payload, rows = _fetch_api(fred_id, api_key, start_date)
            else:
                request_desc, payload, rows = _fetch_csv(fred_id, start_date)
        except Exception as exc:
            result.errors.append(f"{fred_id}: {exc}")
            continue
        result.raw.append((request_desc, payload))
        result.observations.extend((series_id, ts, v) for ts, v in rows)
    return result
