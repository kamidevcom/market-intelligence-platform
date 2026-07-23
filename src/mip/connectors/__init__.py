"""Provider connectors (ADR-0008).

Contract: each connector module exposes

    fetch(env, start_date) -> ConnectorResult

returning normalized observations as (series_id, ts_iso, value) tuples plus the
raw payloads it fetched. Connectors never write to the database and the rest of
the system never talks to provider APIs.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ConnectorResult:
    source: str
    observations: list[tuple[str, str, float]] = field(default_factory=list)
    raw: list[tuple[str, str]] = field(default_factory=list)  # (request, payload)
    skipped_reason: str | None = None
    errors: list[str] = field(default_factory=list)


def get_connectors() -> dict[str, object]:
    from . import chinadata, cftc, eia, fred, yahoo

    return {
        "yahoo": yahoo,
        "fred": fred,
        "eia": eia,
        "cftc": cftc,
        "chinadata": chinadata,
    }
