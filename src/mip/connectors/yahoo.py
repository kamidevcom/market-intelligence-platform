"""Yahoo Finance connector: WTI front-month continuous (CL=F) and OVX.

Unofficial source (accepted risk, ADR-0009): keep everything Yahoo-specific
inside this module so a replacement provider is a one-file change.
"""

from __future__ import annotations

import json
from datetime import date, timedelta

from ..config import SERIES
from . import ConnectorResult

SOURCE = "yahoo"

MONTH_CODES = "FGHJKMNQUVXZ"  # Jan..Dec futures month codes
# CL contracts expire ~3 business days before the 25th of the month preceding
# delivery; day 21 is a conservative proxy for "front month has rolled".
ROLL_DAY = 21
# The rolling M2 series accumulates forward; each fetch is bounded so contract
# rolls rewrite at most this many days of history (ADR-0012).
M2_MAX_FETCH_DAYS = 45


def m2_ticker(today: date | None = None) -> str:
    """Yahoo ticker of the second-month WTI contract, e.g. 'CLV26.NYM'."""
    today = today or date.today()
    # Delivery month of the front contract: next month, or the one after if
    # the front contract has already expired this month.
    months_ahead = 2 if today.day >= ROLL_DAY else 1
    m2_month = today.month + months_ahead + 1  # front + 1
    year = today.year + (m2_month - 1) // 12
    month = (m2_month - 1) % 12 + 1
    return f"CL{MONTH_CODES[month - 1]}{year % 100:02d}.NYM"


def _wanted() -> dict[str, dict[str, str]]:
    """{ticker: {field: series_id}} derived from the series registry."""
    out: dict[str, dict[str, str]] = {}
    for s in SERIES:
        if s.source != SOURCE:
            continue
        ticker, _, fieldname = s.source_id.partition(":")
        if ticker == "CL_M2":  # placeholder resolved per run (ADR-0012)
            ticker = m2_ticker()
        out.setdefault(ticker, {})[fieldname] = s.series_id
    return out


def fetch(env: dict[str, str], start_date: date) -> ConnectorResult:
    result = ConnectorResult(source=SOURCE)
    try:
        import yfinance as yf
    except ImportError:
        result.skipped_reason = "yfinance not installed"
        return result

    m2 = m2_ticker()
    for ticker, fields in _wanted().items():
        # The M2 series is rolling: only recent days belong to the current
        # second-month contract, so its fetch window is bounded (ADR-0012).
        ticker_start = start_date
        if ticker == m2:
            ticker_start = max(start_date,
                               date.today() - timedelta(days=M2_MAX_FETCH_DAYS))
        try:
            df = yf.download(
                ticker, start=ticker_start.isoformat(), interval="1d",
                progress=False, auto_adjust=False, multi_level_index=False,
            )
        except Exception as exc:  # network / provider failure
            result.errors.append(f"{ticker}: {exc}")
            continue
        if df is None or df.empty:
            result.errors.append(f"{ticker}: empty response")
            continue
        result.raw.append((
            f"yfinance download {ticker} start={ticker_start}",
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
