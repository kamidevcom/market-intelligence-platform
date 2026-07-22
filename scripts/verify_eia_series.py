"""Verify candidate EIA v2 series IDs and routes before wiring them into config.

Usage: python scripts/verify_eia_series.py  (requires EIA_API_KEY in .env)
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import requests

from mip.config import load_env

CANDIDATES = [
    # (route, series_id, expected description)
    ("petroleum/stoc/wstk", "WCESTUS1", "US commercial crude stocks (already live)"),
    ("petroleum/stoc/wstk", "W_EPC0_SAX_YCUOK_MBBL", "Cushing, OK crude stocks"),
    ("petroleum/stoc/wstk", "WCSSTUS1", "SPR crude stocks"),
    ("petroleum/stoc/wstk", "WGTSTUS1", "Total motor gasoline stocks"),
    ("petroleum/stoc/wstk", "WDISTUS1", "Distillate fuel oil stocks"),
    ("petroleum/sum/sndw", "WCRFPUS2", "US crude field production"),
    ("petroleum/pnp/wiup", "WPULEUS3", "Refinery percent utilization"),
    ("petroleum/sum/sndw", "WPULEUS3", "Refinery utilization (alt route)"),
    ("petroleum/move/wkly", "WCRIMUS2", "Crude imports"),
    ("petroleum/sum/sndw", "WCRIMUS2", "Crude imports (alt route)"),
    ("petroleum/move/wkly", "WCREXUS2", "Crude exports"),
    ("petroleum/sum/sndw", "WCREXUS2", "Crude exports (alt route)"),
    # STEO (monthly, for OPEC+ production)
    ("steo", "COPR_OPEC", "OPEC crude production (STEO)"),
    ("steo", "PAPR_OPEC", "OPEC petroleum production (STEO alt)"),
]

env = load_env()
key = env.get("EIA_API_KEY", "").strip()
if not key:
    sys.exit("EIA_API_KEY not set")

for route, sid, desc in CANDIDATES:
    url = f"https://api.eia.gov/v2/{route}/data/"
    params = [
        ("api_key", key), ("data[0]", "value"),
        ("facets[seriesId][]" if route == "steo" else "facets[series][]", sid),
        ("sort[0][column]", "period"), ("sort[0][direction]", "desc"), ("length", "3"),
    ]
    if route != "steo":
        params.insert(1, ("frequency", "weekly"))
    try:
        r = requests.get(url, params=params, timeout=30)
        data = r.json().get("response", {}).get("data", [])
        if r.ok and data:
            latest = data[0]
            print(f"OK    {route:22} {sid:24} latest={latest.get('period')} "
                  f"value={latest.get('value')} unit={latest.get('units','?')}")
        else:
            err = r.json().get("error", "no rows")
            print(f"MISS  {route:22} {sid:24} {str(err)[:70]}")
    except Exception as exc:
        print(f"FAIL  {route:22} {sid:24} {exc}")
