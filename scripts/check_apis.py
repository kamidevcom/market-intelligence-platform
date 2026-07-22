"""Connectivity check for all data provider endpoints (run any time)."""

import requests

UA = {"User-Agent": "mip/0.1 (market intelligence platform; research)"}

CHECKS = [
    ("CFTC Socrata (official COT API)",
     "https://publicreporting.cftc.gov/resource/72hh-3qpy.json?$limit=1"),
    ("CFTC main site (history files)",
     "https://www.cftc.gov/dea/newcot/f_disagg.txt"),
    ("EIA API v2 (expects 403 API_KEY_MISSING = reachable)",
     "https://api.eia.gov/v2/petroleum/stoc/wstk/data/?frequency=weekly"),
    ("FRED CSV endpoint",
     "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DFF&cosd=2026-07-01"),
    ("Yahoo Finance",
     "https://query1.finance.yahoo.com/v8/finance/chart/CL=F?range=1d&interval=1d"),
    ("Xoomar COT mirror",
     "https://xoomar.com/api/markets/cot/wti-physical?from=2026-07-01"),
]

for name, url in CHECKS:
    try:
        r = requests.get(url, headers=UA, timeout=30)
        body = r.text[:80].replace("\n", " ")
        print(f"{r.status_code}  {name}\n      {body}\n")
    except Exception as exc:
        print(f"FAIL  {name}\n      {type(exc).__name__}: {exc}\n")
