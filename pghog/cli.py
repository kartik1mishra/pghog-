"""
pghog/cli.py
Command-line interface for pghog.

Usage:
    pghog capture <distinct_id> <event> [--props '{"key":"val"}']
    pghog counts [--days 30]
    pghog users [--days 30]
    pghog funnel signup view_dashboard upgrade [--days 30]
    pghog retention [--days 30]
    pghog top-props <event> <prop_key> [--limit 10]
    pghog export [--fmt json|csv] [--out events.json] [--days 30]
    pghog summary [--out summary.json]
    pghog flush
    pghog demo
"""

import json
import sys
from typing import Optional


def _print_table(rows: list[dict]):
    if not rows:
        print("  (no data)")
        return
    keys = list(rows[0].keys())
    widths = {k: max(len(k), max(len(str(r[k])) for r in rows)) for k in keys}
    header = "  ".join(k.ljust(widths[k]) for k in keys)
    sep = "  ".join("-" * widths[k] for k in keys)
    print(header)
    print(sep)
    for r in rows:
        print("  ".join(str(r[k]).ljust(widths[k]) for k in keys))


def cmd_capture(args: list[str]):
    from pghog.capture import capture
    if len(args) < 2:
        print("Usage: pghog capture <distinct_id> <event> [--props '{...}']")
        sys.exit(1)
    distinct_id, event = args[0], args[1]
    props = {}
    if "--props" in args:
        idx = args.index("--props")
        props = json.loads(args[idx + 1])
    eid = capture(distinct_id, event, props)
    print(f"✓ Captured event '{event}' for '{distinct_id}' → {eid}")


def cmd_counts(args: list[str]):
    from pghog.analytics import event_counts
    days = _get_flag(args, "--days", int)
    results = event_counts(since_days=days)
    label = f"last {days} days" if days else "all time"
    print(f"\nEvent counts ({label}):\n")
    _print_table(results)
    print()


def cmd_users(args: list[str]):
    from pghog.analytics import unique_users
    days = _get_flag(args, "--days", int)
    n = unique_users(since_days=days)
    label = f"last {days} days" if days else "all time"
    print(f"\nUnique users ({label}): {n}\n")


def cmd_funnel(args: list[str]):
    from pghog.analytics import funnel
    days = _get_flag(args, "--days", int)
    steps = [a for a in args if not a.startswith("--")]
    if not steps:
        print("Usage: pghog funnel <step1> <step2> ... [--days N]")
        sys.exit(1)
    results = funnel(steps, since_days=days)
    print(f"\nFunnel analysis:\n")
    _print_table(results)
    print()


def cmd_retention(args: list[str]):
    from pghog.analytics import retention
    days = _get_flag(args, "--days", int) or 30
    results = retention(since_days=days)
    print(f"\nRetention (last {days} days):\n")
    _print_table(results[:15])  # first 15 days
    print()


def cmd_top_props(args: list[str]):
    from pghog.analytics import top_properties
    clean = [a for a in args if not a.startswith("--")]
    if len(clean) < 2:
        print("Usage: pghog top-props <event> <prop_key> [--limit N]")
        sys.exit(1)
    event, prop_key = clean[0], clean[1]
    limit = _get_flag(args, "--limit", int) or 10
    results = top_properties(event, prop_key, limit)
    print(f"\nTop values of '{prop_key}' for event '{event}':\n")
    _print_table(results)
    print()


def cmd_export(args: list[str]):
    from pghog.export import export_events
    fmt = _get_flag(args, "--fmt", str) or "json"
    out = _get_flag(args, "--out", str)
    days = _get_flag(args, "--days", int)
    content = export_events(fmt=fmt, output_path=out, since_days=days)
    if out:
        print(f"✓ Exported to {out}")
    else:
        print(content)


def cmd_summary(args: list[str]):
    from pghog.export import export_summary
    out = _get_flag(args, "--out", str)
    content = export_summary(output_path=out)
    if out:
        print(f"✓ Summary written to {out}")
    else:
        print(content)


def cmd_flush(args: list[str]):
    from pghog.capture import flush
    count = flush(confirm=False)
    confirm = input(f"Delete {count} events? [y/N] ")
    if confirm.lower() == "y":
        flush(confirm=True)
        print(f"✓ Flushed {count} events.")
    else:
        print("Aborted.")


def cmd_demo(args: list[str]):
    """Seed realistic demo data and run a full analytics report."""
    from pghog.capture import capture_batch, flush
    from pghog.analytics import event_counts, unique_users, funnel, retention, top_properties
    from datetime import datetime, timedelta, timezone
    import random

    print("\n🐿  pghog demo — seeding events...\n")
    flush(confirm=True)

    users = [f"user_{i:03d}" for i in range(1, 51)]
    pages = ["/home", "/pricing", "/docs", "/blog", "/signup"]
    now = datetime.now(timezone.utc)
    events = []

    for i, uid in enumerate(users):
        # Every user visits home
        for day in random.sample(range(30), k=random.randint(3, 15)):
            ts = now - timedelta(days=day, hours=random.randint(0, 23))
            events.append({"distinct_id": uid, "event": "page_view",
                           "properties": {"page": random.choice(pages)}, "timestamp": ts})
        # 80% sign up
        if i < 40:
            events.append({"distinct_id": uid, "event": "signup",
                           "properties": {"plan": random.choice(["free", "pro"])},
                           "timestamp": now - timedelta(days=random.randint(0, 29))})
        # 50% view dashboard
        if i < 25:
            events.append({"distinct_id": uid, "event": "view_dashboard",
                           "timestamp": now - timedelta(days=random.randint(0, 20))})
        # 20% upgrade
        if i < 10:
            events.append({"distinct_id": uid, "event": "upgrade",
                           "properties": {"plan": "pro"},
                           "timestamp": now - timedelta(days=random.randint(0, 10))})

    capture_batch(events)
    print(f"✓ Seeded {len(events)} events for {len(users)} users\n")

    print("─" * 50)
    print("EVENT COUNTS (last 30 days)")
    print("─" * 50)
    _print_table(event_counts(since_days=30))

    print(); print("─" * 50)
    print(f"UNIQUE USERS: {unique_users(since_days=30)}")

    print(); print("─" * 50)
    print("FUNNEL: signup → view_dashboard → upgrade")
    print("─" * 50)
    _print_table(funnel(["signup", "view_dashboard", "upgrade"], since_days=30))

    print(); print("─" * 50)
    print("TOP PAGES (page_view event)")
    print("─" * 50)
    _print_table(top_properties("page_view", "page"))
    print()


def _get_flag(args: list[str], flag: str, cast=str) -> Optional[object]:
    if flag in args:
        idx = args.index(flag)
        if idx + 1 < len(args):
            return cast(args[idx + 1])
    return None


COMMANDS = {
    "capture": cmd_capture,
    "counts": cmd_counts,
    "users": cmd_users,
    "funnel": cmd_funnel,
    "retention": cmd_retention,
    "top-props": cmd_top_props,
    "export": cmd_export,
    "summary": cmd_summary,
    "flush": cmd_flush,
    "demo": cmd_demo,
}


def main():
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        sys.exit(0)

    cmd = args[0]
    if cmd not in COMMANDS:
        print(f"Unknown command: {cmd}")
        print(f"Available: {', '.join(COMMANDS)}")
        sys.exit(1)

    COMMANDS[cmd](args[1:])


if __name__ == "__main__":
    main()
