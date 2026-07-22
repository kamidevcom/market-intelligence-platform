"""CFTC Commitments of Traders connector.

Primary: official CFTC Socrata API (publicreporting.cftc.gov, no key).
Fallback: Xoomar COT mirror (parsed from official CFTC files) - used when the
official endpoint is unreachable (e.g. geo-blocked networks return 403 / DNS
failures for cftc.gov).

WTI = NYMEX Light Sweet Crude, CFTC contract market code 067651.
Weekly, positions as of Tuesday, published Friday ~15:30 ET.

Derived series: managed money net position (long - short), total open interest.

Mirror parsing note: the mirror's convenience fields are mislabeled for
disaggregated reports, so we parse its `raw` column array using the official
disaggregated futures-only layout and validate each row with the report's
open-interest identity (OI - total reportable == nonreportable) before use.
"""

from __future__ import annotations

import json
from datetime import date

import requests

from . import ConnectorResult

SOURCE = "cftc"
SOCRATA_URL = "https://publicreporting.cftc.gov/resource/72hh-3qpy.json"
MIRROR_URL = "https://xoomar.com/api/markets/cot/wti-physical"
CONTRACT_CODE = "067651"
TIMEOUT = 120
USER_AGENT = "mip/0.1 (market intelligence platform; research)"

SERIES_MM_NET = "wti.positioning.mm_net"
SERIES_OI = "wti.positioning.open_interest"

# Official disaggregated futures-only column layout (0-indexed) in mirror `raw`.
COL_CONTRACT_CODE = "col_3"
COL_OPEN_INTEREST = "col_7"
COL_MM_LONG = "col_13"
COL_MM_SHORT = "col_14"
COL_TOT_REPT_LONG = "col_19"
COL_TOT_REPT_SHORT = "col_20"
COL_NONREPT_LONG = "col_21"
COL_NONREPT_SHORT = "col_22"


def _fetch_socrata(start_date: date) -> tuple[str, str, list[tuple[str, float, float]]]:
    """Returns (request_desc, payload, rows) with rows = (ts, mm_net, oi)."""
    params = {
        "cftc_contract_market_code": CONTRACT_CODE,
        "$where": f"report_date_as_yyyy_mm_dd >= '{start_date.isoformat()}'",
        "$select": ("report_date_as_yyyy_mm_dd, m_money_positions_long_all, "
                    "m_money_positions_short_all, open_interest_all"),
        "$order": "report_date_as_yyyy_mm_dd",
        "$limit": "5000",
    }
    resp = requests.get(SOCRATA_URL, params=params, timeout=TIMEOUT,
                        headers={"User-Agent": USER_AGENT})
    resp.raise_for_status()
    payload = resp.text
    rows = []
    for row in json.loads(payload):
        ts = row["report_date_as_yyyy_mm_dd"][:10]
        mm_net = (float(row["m_money_positions_long_all"])
                  - float(row["m_money_positions_short_all"]))
        rows.append((ts, mm_net, float(row["open_interest_all"])))
    request_desc = f"GET {SOCRATA_URL} code={CONTRACT_CODE} since={start_date}"
    return request_desc, payload, rows


def _fetch_mirror(start_date: date) -> tuple[str, str, list[tuple[str, float, float]], list[str]]:
    """Same as _fetch_socrata plus a list of per-row validation warnings."""
    resp = requests.get(MIRROR_URL, params={"from": start_date.isoformat()},
                        timeout=TIMEOUT, headers={"User-Agent": USER_AGENT})
    resp.raise_for_status()
    payload = resp.text
    rows, warnings = [], []
    for row in json.loads(payload).get("data", []):
        raw = row.get("raw") or {}
        ts = str(row.get("reportDate", ""))[:10]
        if raw.get(COL_CONTRACT_CODE) != CONTRACT_CODE:
            warnings.append(f"{ts}: unexpected contract code {raw.get(COL_CONTRACT_CODE)}")
            continue
        try:
            oi = float(raw[COL_OPEN_INTEREST])
            mm_long, mm_short = float(raw[COL_MM_LONG]), float(raw[COL_MM_SHORT])
            tot_l, tot_s = float(raw[COL_TOT_REPT_LONG]), float(raw[COL_TOT_REPT_SHORT])
            non_l, non_s = float(raw[COL_NONREPT_LONG]), float(raw[COL_NONREPT_SHORT])
        except (KeyError, TypeError, ValueError) as exc:
            warnings.append(f"{ts}: unparseable row ({exc})")
            continue
        # Official COT identity: OI - total reportable = nonreportable (both sides).
        if oi - tot_l != non_l or oi - tot_s != non_s:
            warnings.append(f"{ts}: open-interest identity failed, row rejected")
            continue
        rows.append((ts, mm_long - mm_short, oi))
    rows.sort(key=lambda r: r[0])
    request_desc = f"GET {MIRROR_URL} from={start_date} (mirror fallback)"
    return request_desc, payload, rows, warnings


def fetch(env: dict[str, str], start_date: date) -> ConnectorResult:
    result = ConnectorResult(source=SOURCE)
    rows: list[tuple[str, float, float]] = []
    try:
        request_desc, payload, rows = _fetch_socrata(start_date)
        result.raw.append((request_desc, payload))
    except Exception as exc:
        result.errors.append(f"official CFTC API unavailable ({exc}); trying mirror")
        try:
            request_desc, payload, rows, warnings = _fetch_mirror(start_date)
            result.raw.append((request_desc, payload))
            result.errors.extend(f"mirror: {w}" for w in warnings)
        except Exception as exc2:
            result.errors.append(f"mirror also failed: {exc2}")
            return result

    for ts, mm_net, oi in rows:
        result.observations.append((SERIES_MM_NET, ts, mm_net))
        result.observations.append((SERIES_OI, ts, oi))
    if not rows:
        result.errors.append("COT: no rows returned")
    return result
