"""
pghog/analytics.py
Query engine — counts, funnels, retention, top properties.
"""

import json
import sqlite3
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Optional

from .capture import _get_conn


# ──────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────

def _rows(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
    return conn.execute(sql, params).fetchall()


def _date_bounds(since_days: Optional[int]):
    if since_days is None:
        return None, None
    end = datetime.now(timezone.utc)
    start = end - timedelta(days=since_days)
    return start.isoformat(), end.isoformat()


# ──────────────────────────────────────────────
# Public API
# ──────────────────────────────────────────────

def event_counts(since_days: Optional[int] = None) -> list[dict]:
    """
    Return total occurrences of each event type.

    Args:
        since_days: Limit to last N days. None = all time.

    Returns:
        [{"event": str, "count": int}, ...]  sorted by count desc.
    """
    conn = _get_conn()
    start, end = _date_bounds(since_days)

    if start:
        rows = _rows(conn,
            "SELECT event, COUNT(*) AS cnt FROM events "
            "WHERE timestamp BETWEEN ? AND ? GROUP BY event ORDER BY cnt DESC",
            (start, end))
    else:
        rows = _rows(conn,
            "SELECT event, COUNT(*) AS cnt FROM events GROUP BY event ORDER BY cnt DESC")

    return [{"event": r["event"], "count": r["cnt"]} for r in rows]


def unique_users(since_days: Optional[int] = None) -> int:
    """Count distinct users who fired at least one event."""
    conn = _get_conn()
    start, end = _date_bounds(since_days)
    if start:
        row = conn.execute(
            "SELECT COUNT(DISTINCT distinct_id) FROM events WHERE timestamp BETWEEN ? AND ?",
            (start, end)).fetchone()
    else:
        row = conn.execute("SELECT COUNT(DISTINCT distinct_id) FROM events").fetchone()
    return row[0]


def funnel(steps: list[str], since_days: Optional[int] = None) -> list[dict]:
    """
    Ordered funnel analysis.

    For each step, counts how many distinct users reached *at least* that step
    (in order). Conversion rate is relative to step 1.

    Args:
        steps:      Ordered list of event names.
        since_days: Limit to last N days.

    Returns:
        [{"step": str, "users": int, "conversion_pct": float}, ...]
    """
    conn = _get_conn()
    start, end = _date_bounds(since_days)

    # Pull all relevant events, sorted per user by time
    base_filter = "WHERE event IN ({})".format(",".join("?" * len(steps)))
    params: list = list(steps)
    if start:
        base_filter += " AND timestamp BETWEEN ? AND ?"
        params += [start, end]

    rows = _rows(conn,
        f"SELECT distinct_id, event, timestamp FROM events {base_filter} ORDER BY distinct_id, timestamp",
        tuple(params))

    # Group by user
    user_events: dict[str, list[str]] = defaultdict(list)
    for r in rows:
        user_events[r["distinct_id"]].append(r["event"])

    # Check ordered completion per user
    step_counts = [0] * len(steps)
    for uid, evts in user_events.items():
        idx = 0
        for e in evts:
            if idx < len(steps) and e == steps[idx]:
                idx += 1
        for i in range(idx):
            step_counts[i] += 1

    top = step_counts[0] if step_counts[0] > 0 else 1
    return [
        {
            "step": steps[i],
            "users": step_counts[i],
            "conversion_pct": round(step_counts[i] / top * 100, 1),
        }
        for i in range(len(steps))
    ]


def retention(since_days: int = 30, cohort_size_days: int = 1) -> list[dict]:
    """
    Day-N retention: for users who first appeared on day 0, how many returned on day N?

    Args:
        since_days:        Window to analyse.
        cohort_size_days:  Group cohort days together (default 1 = daily).

    Returns:
        [{"day": int, "users_retained": int, "retention_pct": float}, ...]
    """
    conn = _get_conn()
    start, end = _date_bounds(since_days)

    rows = _rows(conn,
        "SELECT distinct_id, MIN(timestamp) AS first_seen, timestamp AS ts "
        "FROM events WHERE timestamp BETWEEN ? AND ? "
        "GROUP BY distinct_id, DATE(timestamp)",
        (start, end))

    # Build {user: first_date}
    first_seen: dict[str, str] = {}
    activity: dict[str, set[int]] = defaultdict(set)  # user -> set of day offsets

    for r in rows:
        uid = r["distinct_id"]
        first_date = r["first_seen"][:10]
        if uid not in first_seen:
            first_seen[uid] = first_date
        fs = datetime.fromisoformat(first_seen[uid])
        ts = datetime.fromisoformat(r["ts"][:10])
        day_offset = (ts - fs).days
        activity[uid].add(day_offset)

    cohort_size = len(first_seen)
    if cohort_size == 0:
        return []

    max_day = since_days
    result = []
    for day in range(0, max_day + 1, cohort_size_days):
        retained = sum(1 for uid, days in activity.items() if day in days)
        result.append({
            "day": day,
            "users_retained": retained,
            "retention_pct": round(retained / cohort_size * 100, 1),
        })
    return result


def top_properties(event: str, prop_key: str, limit: int = 10) -> list[dict]:
    """
    Most common values of a property key for a given event.

    Args:
        event:    Event name to filter on.
        prop_key: Property key to analyse.
        limit:    Top N results.

    Returns:
        [{"value": str, "count": int}, ...]
    """
    conn = _get_conn()
    rows = _rows(conn,
        "SELECT properties FROM events WHERE event = ?", (event,))

    counter: dict = defaultdict(int)
    for r in rows:
        props = json.loads(r["properties"] or "{}")
        val = props.get(prop_key)
        if val is not None:
            counter[str(val)] += 1

    sorted_vals = sorted(counter.items(), key=lambda x: x[1], reverse=True)[:limit]
    return [{"value": v, "count": c} for v, c in sorted_vals]
