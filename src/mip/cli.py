"""CLI: mip init | ingest | narrative | status."""

from __future__ import annotations

import argparse
import sys
from datetime import date, timedelta

from . import db, narrative, quality, snapshot as snapshot_mod
from .config import (ASSET, DEFAULT_LOOKBACK_DAYS, REFETCH_OVERLAP_DAYS,
                     SERIES, default_db_path, load_env)
from .connectors import get_connectors


def _open(init: bool = True):
    conn = db.connect(default_db_path())
    if init:
        db.init_db(conn)
        db.register_series(conn, SERIES)
    return conn


def cmd_init(_args) -> int:
    conn = _open()
    print(f"Database initialized at {default_db_path()}")
    print(f"Registered {len(SERIES)} series for asset {ASSET}.")
    conn.close()
    return 0


def cmd_ingest(args) -> int:
    conn = _open()
    env = load_env()
    connectors = get_connectors()
    today = date.today()
    exit_code = 0

    for name, module in connectors.items():
        series_for_source = [s for s in SERIES if s.source == name]
        if not series_for_source:
            continue
        # Incremental start: earliest (last_ts - overlap) across the source's series.
        starts = []
        for s in series_for_source:
            last = db.last_ts(conn, s.series_id)
            if last is None:
                starts.append(today - timedelta(days=args.days))
            else:
                starts.append(date.fromisoformat(last) - timedelta(days=REFETCH_OVERLAP_DAYS))
        start_date = min(starts)

        print(f"[{name}] fetching since {start_date} ...", flush=True)
        result = module.fetch(env, start_date)

        if result.skipped_reason:
            print(f"[{name}] SKIPPED: {result.skipped_reason}")
            db.record_issue(conn, None, "missing_source", f"{name}: {result.skipped_reason}")
            continue
        for request, payload in result.raw:
            db.save_raw(conn, name, request, payload)
        counts = db.insert_observations(conn, result.observations)
        print(f"[{name}] observations: {counts['new']} new, "
              f"{counts['revised']} revised, {counts['unchanged']} unchanged")
        for err in result.errors:
            print(f"[{name}] ERROR: {err}")
            db.record_issue(conn, None, "missing_source", f"{name}: {err}")
        if result.errors and not result.observations:
            exit_code = 1

    conn.close()
    return exit_code


def cmd_status(_args) -> int:
    conn = _open()
    today = date.today()
    print(f"{'series':40} {'last obs':12} {'age':>5}  state")
    print("-" * 75)
    for s in SERIES:
        last = db.last_ts(conn, s.series_id)
        if last is None:
            print(f"{s.series_id:40} {'-':12} {'-':>5}  MISSING")
            continue
        age = (today - date.fromisoformat(last)).days
        state = "STALE" if age > s.max_staleness_days else "ok"
        print(f"{s.series_id:40} {last:12} {age:>4}d  {state}")
    conn.close()
    return 0


def _build_state(conn):
    """Shared pipeline: quality -> snapshot -> assessment -> diff -> persist."""
    report = quality.run_checks(conn)
    snap = snapshot_mod.build_snapshot(conn, report)
    previous = db.recent_snapshots(conn, ASSET, n=1)
    prev_facts = previous[0]["facts"] if previous else None
    assessment = narrative.assess(snap)
    changes = narrative.diff_snapshots(snap, prev_facts)
    db.save_snapshot(conn, ASSET, snap)
    return snap, assessment, changes


def cmd_narrative(_args) -> int:
    conn = _open()
    snap, assessment, changes = _build_state(conn)
    print(narrative.render(snap, assessment, changes))
    conn.close()
    return 0


def cmd_dashboard(args) -> int:
    from pathlib import Path

    from . import dashboard

    conn = _open()
    snap, assessment, changes = _build_state(conn)
    langs = ["en", "fa"] if args.lang == "both" else [args.lang]
    written = dashboard.generate(
        conn, snap, assessment, changes,
        Path.cwd() / "reports", langs=langs,
    )
    conn.close()
    for lang, path in written.items():
        print(f"Dashboard ({lang}) written to {path}")
    if not args.no_open:
        import webbrowser
        open_lang = "fa" if args.lang == "fa" else "en"
        webbrowser.open(written[open_lang].as_uri())
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="mip",
        description="Market Intelligence Platform - explainable WTI market intelligence.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init", help="create the database and register series")

    p_ingest = sub.add_parser("ingest", help="fetch new data from all connectors")
    p_ingest.add_argument("--days", type=int, default=DEFAULT_LOOKBACK_DAYS,
                          help="history window for first-time fetch (default: %(default)s)")

    sub.add_parser("status", help="freshness of every series")
    sub.add_parser("narrative", help="build snapshot and print the market narrative")

    p_dash = sub.add_parser("dashboard", help="render the HTML panel (reports/dashboard.html)")
    p_dash.add_argument("--no-open", action="store_true", help="do not open the browser")
    p_dash.add_argument("--lang", choices=["en", "fa", "both"], default="both",
                        help="panel language: en, fa, or both (default: both)")

    args = parser.parse_args(argv)
    handler = {"init": cmd_init, "ingest": cmd_ingest,
               "status": cmd_status, "narrative": cmd_narrative,
               "dashboard": cmd_dashboard}[args.command]
    return handler(args)


if __name__ == "__main__":
    sys.exit(main())
