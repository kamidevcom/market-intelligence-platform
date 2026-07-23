"""CLI: mip init | ingest | status | narrative | scenarios | history | event | events | dashboard."""

from __future__ import annotations

import argparse
import sys
from datetime import date, timedelta

from . import db, narrative, quality, scenarios as scenarios_mod, snapshot as snapshot_mod
from .config import (ASSET, REFETCH_OVERLAP_DAYS, SERIES, default_db_path,
                     load_env, lookback_days)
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
        # Incremental start: earliest (last_ts - overlap) across the source's
        # series. A series whose stored history starts later than the desired
        # lookback triggers a one-time backfill (append-only store absorbs it).
        first_fetch_days = args.days if args.days is not None else lookback_days(name)
        target_start = today - timedelta(days=first_fetch_days)
        starts = []
        for s in series_for_source:
            last = db.last_ts(conn, s.series_id)
            first = db.first_ts(conn, s.series_id)
            needs_backfill = (first is not None
                              and date.fromisoformat(first) > target_start + timedelta(days=90))
            if last is None or needs_backfill:
                starts.append(target_start)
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
    snap["events"] = db.list_events(conn, ASSET, status="active", limit=20)
    previous = db.recent_snapshots(conn, ASSET, n=1)
    prev_facts = previous[0]["facts"] if previous else None
    prev_assessment = previous[0]["assessment"] if previous else None
    assessment = narrative.assess(snap)
    changes = narrative.diff_snapshots(snap, prev_facts)
    db.save_snapshot(conn, ASSET, snap, assessment)
    return snap, assessment, changes, prev_assessment


def cmd_narrative(_args) -> int:
    conn = _open()
    snap, assessment, changes, _prev = _build_state(conn)
    print(narrative.render(snap, assessment, changes))
    conn.close()
    return 0


def cmd_scenarios(_args) -> int:
    conn = _open()
    snap, assessment, _changes, _prev = _build_state(conn)
    print(scenarios_mod.render(scenarios_mod.build(snap, assessment)))
    conn.close()
    return 0


def cmd_history(args) -> int:
    conn = _open()
    history = db.snapshot_history(conn, ASSET, limit=args.limit)
    conn.close()
    if not history:
        print("No stored assessments yet - run `mip narrative` or `mip dashboard` first.")
        return 0
    rows = narrative.history_rows(history)
    print(f"{'date':12} {'bias':22} {'confidence':11} balance")
    print("-" * 78)
    for row in rows:
        print(f"{row['date']:12} {row['bias']:22} {row['confidence']:11} {row['balance']}")
        for change in row["changes"]:
            print(f"{'':12}   * {change}")
    return 0


def cmd_event_add(args) -> int:
    if args.type not in db.EVENT_TYPES:
        print(f"Unknown type. Choose from: {', '.join(db.EVENT_TYPES)}")
        return 2
    if args.polarity not in db.EVENT_POLARITIES:
        print(f"Unknown polarity. Choose from: {', '.join(db.EVENT_POLARITIES)}")
        return 2
    if args.importance not in db.EVENT_IMPORTANCE:
        print(f"Unknown importance. Choose from: {', '.join(db.EVENT_IMPORTANCE)}")
        return 2
    try:
        date.fromisoformat(args.date)
    except ValueError:
        print("--date must be ISO YYYY-MM-DD")
        return 2
    conn = _open()
    eid = db.insert_event(
        conn,
        event_date=args.date,
        event_type=args.type,
        asset=ASSET,
        title=args.title,
        summary=args.summary,
        polarity=args.polarity,
        importance=args.importance,
    )
    conn.close()
    print(f"Event #{eid} added ({args.type}, {args.polarity}, {args.importance}).")
    return 0


def cmd_events(args) -> int:
    conn = _open()
    status = None if args.all else "active"
    rows = db.list_events(conn, ASSET, status=status, limit=args.limit)
    conn.close()
    if not rows:
        print("No events." + ("" if args.all else " (active only — try --all)"))
        return 0
    print(f"{'id':>4} {'date':12} {'type':14} {'pol':8} {'imp':6} {'status':8} title")
    print("-" * 90)
    for r in rows:
        print(f"{r['id']:4} {r['event_date']:12} {r['event_type']:14} "
              f"{r['polarity']:8} {r['importance']:6} {r['status']:8} {r['title']}")
    return 0


def cmd_event_resolve(args) -> int:
    conn = _open()
    ok = db.resolve_event(conn, args.id)
    conn.close()
    if not ok:
        print(f"No active event with id={args.id}.")
        return 1
    print(f"Event #{args.id} marked resolved.")
    return 0


def cmd_dashboard(args) -> int:
    from pathlib import Path

    from . import dashboard

    conn = _open()
    snap, assessment, changes, prev_assessment = _build_state(conn)
    langs = ["en", "fa"] if args.lang == "both" else [args.lang]
    history = db.snapshot_history(conn, ASSET)
    written = dashboard.generate(
        conn, snap, assessment, changes,
        Path.cwd() / "reports", langs=langs,
        prev_assessment=prev_assessment,
        history_rows=narrative.history_rows(history),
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
    p_ingest.add_argument("--days", type=int, default=None,
                          help="history window for first-time fetch "
                               "(default: per-source, 5y market / 11y EIA)")

    sub.add_parser("status", help="freshness of every series")
    sub.add_parser("narrative", help="build snapshot and print the market narrative")
    sub.add_parser("scenarios",
                   help="bullish / bearish / base scenarios with catalysts, "
                        "invalidation conditions and contradictions (ADR-0015)")

    p_hist = sub.add_parser("history", help="how bias / confidence / balance evolved over time")
    p_hist.add_argument("--limit", type=int, default=90,
                        help="max days shown (default: %(default)s)")

    p_event = sub.add_parser("event", help="curated event log (Phase 4, ADR-0014)")
    event_sub = p_event.add_subparsers(dest="event_command", required=True)
    p_add = event_sub.add_parser("add", help="add a curated market event")
    p_add.add_argument("--date", required=True, help="event date YYYY-MM-DD")
    p_add.add_argument("--type", required=True, choices=list(db.EVENT_TYPES))
    p_add.add_argument("--title", required=True)
    p_add.add_argument("--summary", required=True)
    p_add.add_argument("--polarity", required=True, choices=list(db.EVENT_POLARITIES))
    p_add.add_argument("--importance", default="medium",
                       choices=list(db.EVENT_IMPORTANCE))
    p_add.set_defaults(_event_handler=cmd_event_add)

    p_list = event_sub.add_parser("list", help="list events (default: active)")
    p_list.add_argument("--all", action="store_true", help="include resolved events")
    p_list.add_argument("--limit", type=int, default=30)
    p_list.set_defaults(_event_handler=cmd_events)

    p_res = event_sub.add_parser("resolve", help="mark an active event as resolved")
    p_res.add_argument("id", type=int)
    p_res.set_defaults(_event_handler=cmd_event_resolve)

    # Alias: `mip events` -> list
    p_events = sub.add_parser("events", help="list curated events (alias for event list)")
    p_events.add_argument("--all", action="store_true")
    p_events.add_argument("--limit", type=int, default=30)

    p_dash = sub.add_parser("dashboard", help="render the HTML panel (reports/dashboard.html)")
    p_dash.add_argument("--no-open", action="store_true", help="do not open the browser")
    p_dash.add_argument("--lang", choices=["en", "fa", "both"], default="both",
                        help="panel language: en, fa, or both (default: both)")

    args = parser.parse_args(argv)
    if args.command == "event":
        return args._event_handler(args)
    if args.command == "events":
        return cmd_events(args)
    handler = {"init": cmd_init, "ingest": cmd_ingest,
               "status": cmd_status, "narrative": cmd_narrative,
               "scenarios": cmd_scenarios, "history": cmd_history,
               "dashboard": cmd_dashboard}[args.command]
    return handler(args)


if __name__ == "__main__":
    sys.exit(main())
