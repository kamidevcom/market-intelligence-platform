"""SQLite storage. The only module that talks SQL (contained Postgres migration path, ADR-0010)."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from importlib import resources
from pathlib import Path

import pandas as pd

from .config import SeriesDef

VALUE_TOLERANCE = 1e-9


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    schema = resources.files("mip").joinpath("schema.sql").read_text(encoding="utf-8")
    conn.executescript(schema)
    _migrate(conn)
    conn.commit()


def _migrate(conn: sqlite3.Connection) -> None:
    """Idempotent in-place migrations for databases created by older versions."""
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(snapshots)")}
    if "assessment_json" not in cols:
        conn.execute("ALTER TABLE snapshots ADD COLUMN assessment_json TEXT")


def register_series(conn: sqlite3.Connection, series: list[SeriesDef]) -> None:
    conn.executemany(
        """INSERT INTO series (series_id, asset, category, source, source_id,
                               frequency, unit, description, max_staleness_days)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT(series_id) DO UPDATE SET
               asset=excluded.asset, category=excluded.category,
               source=excluded.source, source_id=excluded.source_id,
               frequency=excluded.frequency, unit=excluded.unit,
               description=excluded.description,
               max_staleness_days=excluded.max_staleness_days""",
        [(s.series_id, s.asset, s.category, s.source, s.source_id,
          s.frequency, s.unit, s.description, s.max_staleness_days) for s in series],
    )
    conn.commit()


def insert_observations(
    conn: sqlite3.Connection, obs: list[tuple[str, str, float]]
) -> dict[str, int]:
    """Append-only insert with revision detection.

    For each (series_id, ts, value): insert if new; insert flagged as revision
    if the current stored value differs; skip if unchanged.
    """
    counts = {"new": 0, "revised": 0, "unchanged": 0}
    now = utcnow_iso()
    cur = conn.cursor()
    for series_id, ts, value in obs:
        row = cur.execute(
            "SELECT value FROM observations WHERE series_id=? AND ts=? "
            "ORDER BY id DESC LIMIT 1",
            (series_id, ts),
        ).fetchone()
        if row is None:
            cur.execute(
                "INSERT INTO observations (series_id, ts, value, ingested_at, is_revision) "
                "VALUES (?, ?, ?, ?, 0)",
                (series_id, ts, value, now),
            )
            counts["new"] += 1
        elif abs(row["value"] - value) > VALUE_TOLERANCE:
            cur.execute(
                "INSERT INTO observations (series_id, ts, value, ingested_at, is_revision) "
                "VALUES (?, ?, ?, ?, 1)",
                (series_id, ts, value, now),
            )
            counts["revised"] += 1
        else:
            counts["unchanged"] += 1
    conn.commit()
    return counts


def series_frame(conn: sqlite3.Connection, series_id: str) -> pd.Series:
    """Current values (latest ingest per ts) as a pandas Series indexed by date."""
    df = pd.read_sql_query(
        "SELECT ts, value FROM observations WHERE series_id = ? ORDER BY ts, id",
        conn, params=(series_id,),
    )
    if df.empty:
        return pd.Series(dtype=float, name=series_id)
    df = df.drop_duplicates(subset="ts", keep="last")
    out = pd.Series(df["value"].values, index=pd.to_datetime(df["ts"]), name=series_id)
    return out.sort_index()


def last_ts(conn: sqlite3.Connection, series_id: str) -> str | None:
    row = conn.execute(
        "SELECT MAX(ts) AS m FROM observations WHERE series_id = ?", (series_id,)
    ).fetchone()
    return row["m"]


def first_ts(conn: sqlite3.Connection, series_id: str) -> str | None:
    row = conn.execute(
        "SELECT MIN(ts) AS m FROM observations WHERE series_id = ?", (series_id,)
    ).fetchone()
    return row["m"]


def save_raw(conn: sqlite3.Connection, source: str, request: str, payload: str) -> None:
    conn.execute(
        "INSERT INTO raw_payloads (source, fetched_at, request, payload) VALUES (?, ?, ?, ?)",
        (source, utcnow_iso(), request, payload),
    )
    conn.commit()


def save_snapshot(conn: sqlite3.Connection, asset: str, facts: dict,
                  assessment: dict | None = None) -> None:
    conn.execute(
        "INSERT INTO snapshots (created_at, asset, facts_json, assessment_json) "
        "VALUES (?, ?, ?, ?)",
        (utcnow_iso(), asset, json.dumps(facts),
         json.dumps(assessment) if assessment is not None else None),
    )
    conn.commit()


def _snapshot_row(r: sqlite3.Row) -> dict:
    return {
        "created_at": r["created_at"],
        "facts": json.loads(r["facts_json"]),
        "assessment": json.loads(r["assessment_json"]) if r["assessment_json"] else None,
    }


def recent_snapshots(conn: sqlite3.Connection, asset: str, n: int = 2) -> list[dict]:
    """Most recent snapshots, newest first."""
    rows = conn.execute(
        "SELECT created_at, facts_json, assessment_json FROM snapshots "
        "WHERE asset = ? ORDER BY id DESC LIMIT ?",
        (asset, n),
    ).fetchall()
    return [_snapshot_row(r) for r in rows]


def snapshot_history(conn: sqlite3.Connection, asset: str,
                     limit: int = 90) -> list[dict]:
    """One snapshot per calendar day (the day's latest wins), oldest first.

    Only snapshots that carry an assessment participate - the history view is
    about how the market view evolved, not about raw fact storage.
    """
    rows = conn.execute(
        """SELECT created_at, facts_json, assessment_json FROM snapshots
           WHERE asset = ? AND assessment_json IS NOT NULL
             AND id IN (SELECT MAX(id) FROM snapshots
                        WHERE asset = ? AND assessment_json IS NOT NULL
                        GROUP BY substr(created_at, 1, 10))
           ORDER BY id DESC LIMIT ?""",
        (asset, asset, limit),
    ).fetchall()
    return [_snapshot_row(r) for r in reversed(rows)]


def record_issue(conn: sqlite3.Connection, series_id: str | None,
                 issue_type: str, detail: str) -> None:
    conn.execute(
        "INSERT INTO quality_issues (created_at, series_id, issue_type, detail) "
        "VALUES (?, ?, ?, ?)",
        (utcnow_iso(), series_id, issue_type, detail),
    )
    conn.commit()


# --- Curated events (ADR-0014) -------------------------------------------------

EVENT_TYPES = ("OPEC_DECISION", "GEOPOLITICAL", "SUPPLY_SHOCK",
               "DEMAND_SHOCK", "POLICY", "OTHER")
EVENT_POLARITIES = ("bullish", "bearish", "mixed", "unclear")
EVENT_IMPORTANCE = ("low", "medium", "high")
EVENT_STATUSES = ("active", "resolved")


def insert_event(conn: sqlite3.Connection, *, event_date: str, event_type: str,
                 asset: str, title: str, summary: str, polarity: str,
                 importance: str, source: str = "curated") -> int:
    cur = conn.execute(
        """INSERT INTO events
           (created_at, event_date, event_type, asset, title, summary,
            polarity, importance, status, source)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'active', ?)""",
        (utcnow_iso(), event_date, event_type, asset, title, summary,
         polarity, importance, source),
    )
    conn.commit()
    return int(cur.lastrowid)


def resolve_event(conn: sqlite3.Connection, event_id: int) -> bool:
    cur = conn.execute(
        "UPDATE events SET status='resolved', resolved_at=? "
        "WHERE id=? AND status='active'",
        (utcnow_iso(), event_id),
    )
    conn.commit()
    return cur.rowcount > 0


def list_events(conn: sqlite3.Connection, asset: str,
                status: str | None = "active", limit: int = 50) -> list[dict]:
    if status:
        rows = conn.execute(
            "SELECT * FROM events WHERE asset=? AND status=? "
            "ORDER BY event_date DESC, id DESC LIMIT ?",
            (asset, status, limit),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM events WHERE asset=? "
            "ORDER BY event_date DESC, id DESC LIMIT ?",
            (asset, limit),
        ).fetchall()
    return [dict(r) for r in rows]
