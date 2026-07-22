"""Yahoo Finance connector: WTI front-month continuous (CL=F) and OVX.

Unofficial source (accepted risk, ADR-0009): keep everything Yahoo-specific
inside this module so a replacement provider is a one-file change.
"""

from __future__ import annotations

import json
from datetime import date

from ..config import SERIES
from . import ConnectorResult

SOURCE = "yahoo"


def _wanted() -> dict[str, dict[str, str]]:
    """{ticker: {field: series_id}} derived from the series registry."""
    out: dict[str, dict[str, str]] = {}
    for s in SERIES:
        if s.source != SOURCE:
            continue
        ticker, _, fieldname = s.source_id.partition(":")
        out.setdefault(ticker, {})[fieldname] = s.series_id
    return out


def fetch(env: dict[str, str], start_date: date) -> ConnectorResult:
    result = ConnectorResult(source=SOURCE)
    try:
        import yfinance as yf
    except ImportError:
        result.skipped_reason = "yfinance not installed"
        return result

    for ticker, fields in _wanted().items():
        try:
            df = yf.download(
                ticker, start=start_date.isoformat(), interval="1d",
                progress=False, auto_adjust=False, multi_level_index=False,
            )
        except Exception as exc:  # network / provider failure
            result.errors.append(f"{ticker}: {exc}")
            continue
        if df is None or df.empty:
            result.errors.append(f"{ticker}: empty response")
            continue
        result.raw.append((
            f"yfinance download {ticker} start={start_date}",
            df.to_json(orient="split", date_format="iso"),
        ))
        for fieldname, series_id in fields.items():
            if fieldname not in df.columns:
                result.errors.append(f"{ticker}: field {fieldname} missing")
                continue
            col = df[fieldname].dropna()
            for ts, value in col.items():
                if float(value) == 0.0 and fieldname != "Volume":
                    continue  # Yahoo occasionally emits zero-price rows
                result.observations.append(
                    (series_id, ts.date().isoformat(), float(value))
                )
    return result
