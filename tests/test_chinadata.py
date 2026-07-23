"""chinadata.live connector parsing (no network)."""

import json
from datetime import date
from unittest.mock import patch

from mip.connectors import chinadata


class _Resp:
    def __init__(self, payload: dict, status: int = 200):
        self.status_code = status
        self.text = json.dumps(payload)

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


def test_pmi_fetch_filters_by_start_and_normalizes_month():
    payload = {
        "success": True,
        "data": {
            "data": [
                {"date": "2024-01", "value": 49.2},
                {"date": "2025-06", "value": 49.7},
                {"date": "2026-06", "value": 50.3},
            ]
        },
    }
    with patch("mip.connectors.chinadata.requests.get",
               return_value=_Resp(payload)) as mock_get:
        req, raw, rows = chinadata._fetch_pmi(date(2025, 1, 1))
    assert mock_get.called
    assert ("2025-06-01", 49.7) in rows
    assert ("2026-06-01", 50.3) in rows
    assert all(ts >= "2025-01-01" for ts, _ in rows)


def test_crude_imports_stored_as_billions_usd():
    payload = {
        "success": True,
        "monthly": [
            {"month": "2026-04", "value_usd": 20_000_000_000},
            {"month": "2026-05", "value_usd": 26_688_738_228},
        ],
    }
    with patch("mip.connectors.chinadata.requests.get",
               return_value=_Resp(payload)):
        _req, _raw, rows = chinadata._fetch_crude_imports(date(2026, 1, 1))
    by_ts = dict(rows)
    assert by_ts["2026-04-01"] == 20.0
    assert abs(by_ts["2026-05-01"] - 26.688738228) < 1e-6
