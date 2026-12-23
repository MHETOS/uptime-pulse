"""Command line interface.

    python -m uptime_pulse check https://example.com
    python -m uptime_pulse check --config targets.json --alert
    python -m uptime_pulse dashboard --out dashboard.html
    python -m uptime_pulse history --limit 20

Exit code of `check` is 0 when every target is UP, 1 otherwise, so it
drops straight into cron / Task Scheduler / a CI job.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import telegram
from .checker import check_url
from .dashboard import write_dashboard
from .store import Store


def load_targets(config_path: str) -> list[dict]:
    """Load [{"name": ..., "url": ..., "expected_status": [200]}] from JSON."""
    data = json.loads(Path(config_path).read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = data.get("targets", [])
    targets = []
    for item in data:
        if isinstance(item, str):
            targets.append({"name": item, "url": item})
        elif isinstance(item, dict) and item.get("url"):
            targets.append(
                {
                    "name": item.get("name") or item["url"],
                    "url": item["url"],
                    "expected_status": item.get("expected_status"),
                }
            )
        else:
            raise ValueError(f"invalid target entry: {item!r}")
    if not targets:
        raise ValueError("config contains no targets")
    return targets


def cmd_check(args: argparse.Namespace) -> int:
    if args.config:
        targets = load_targets(args.config)
    elif args.urls:
        targets = [{"name": u, "url": u} for u in args.urls]
    else:
        print("error: give at least one URL or --config targets.json", file=sys.stderr)
        return 2

    all_ok = True
    with Store(args.db) as store:
        for target in targets:
            previous = store.last_ok(target["url"])
            expected = target.get("expected_status")
            result = check_url(
                target["url"],
                name=target["name"],
                timeout=args.timeout,
                expected_status=tuple(expected) if expected else None,
            )
            store.record(result)
            print(result.line())
            all_ok = all_ok and result.ok
            # Alert only on a state change (or first-ever DOWN), not on
            # every run, so a long outage does not spam the chat.
            if args.alert and previous is not result.ok:
                if telegram.configured():
                    telegram.send_alert(
                        f"uptime-pulse: {result.name} is "
                        f"{'UP again' if result.ok else 'DOWN'} ({result.url})"
                        + (f" - {result.error}" if result.error else "")
                    )
                else:
                    print(
                        "note: --alert set but Telegram env vars are missing; "
                        "alert skipped",
                        file=sys.stderr,
                    )
    return 0 if all_ok else 1


def cmd_dashboard(args: argparse.Namespace) -> int:
    with Store(args.db) as store:
        path = write_dashboard(store, args.out)
    print(f"dashboard written to {path}")
    return 0


def cmd_history(args: argparse.Namespace) -> int:
    with Store(args.db) as store:
        rows = store.history(limit=args.limit)
    if not rows:
        print("no checks recorded yet")
        return 0
    for row in rows:
        mark = "UP  " if row["ok"] else "DOWN"
        code = row["status_code"] if row["status_code"] is not None else "-"
        print(f"{row['checked_at']}  [{mark}]  {row['name']}  status={code}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="uptime-pulse", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_check = sub.add_parser("check", help="check targets once and record results")
    p_check.add_argument("urls", nargs="*", help="URLs to check")
    p_check.add_argument("--config", help="JSON file with a list of targets")
    p_check.add_argument("--db", default="uptime.db", help="SQLite file (default: uptime.db)")
    p_check.add_argument("--timeout", type=float, default=10.0, help="per-request timeout, seconds")
    p_check.add_argument(
        "--alert",
        action="store_true",
        help="send a Telegram alert on UP/DOWN changes (needs env vars, see README)",
    )
    p_check.set_defaults(func=cmd_check)

    p_dash = sub.add_parser("dashboard", help="generate the HTML status dashboard")
    p_dash.add_argument("--db", default="uptime.db")
    p_dash.add_argument("--out", default="dashboard.html")
    p_dash.set_defaults(func=cmd_dashboard)

    p_hist = sub.add_parser("history", help="print recent checks")
    p_hist.add_argument("--db", default="uptime.db")
    p_hist.add_argument("--limit", type=int, default=20)
    p_hist.set_defaults(func=cmd_history)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
