"""
pghog/export.py
Export events and analytics results to JSON or CSV.
"""

import csv
import json
import sqlite3
from datetime import datetime, timezone
from io import StringIO
from pathlib import Path
from typing import Literal

from .capture import _get_conn


def export_events(
    fmt: Literal["json", "csv"] = "json",
    output_path: Optional[str] = None,
    since_days: Optional[int] = None,
) -> str:
    """
    Export all captured events to JSON or CSV.

    Args:
        fmt:         'json' or 'csv'.
        output_path: File path to write. If None, returns string.
        since_days:  Limit to last N days.

    Returns:
        String content (and writes file if output_path given).
    """
    from .analytics import _date_bounds, _rows
    conn = _get_conn()
    start, end = _date_bounds(since_days)

    if start:
        rows = _rows(conn,
            "SELECT * FROM events WHERE timestamp BETWEEN ? AND ? ORDER BY timestamp",
            (start, end))
    else:
        rows = _rows(conn, "SELECT * FROM events ORDER BY timestamp")

    records = [
        {
            "id": r["id"],
            "distinct_id": r["distinct_id"],
            "event": r["event"],
            "properties": json.loads(r["properties"] or "{}"),
            "timestamp": r["timestamp"],
        }
        for r in rows
    ]

    if fmt == "json":
        content = json.dumps(records, indent=2)
    else:
        buf = StringIO()
        if records:
            flat = [
                {**{k: v for k, v in rec.items() if k != "properties"},
                 **{f"prop_{k}": v for k, v in rec["properties"].items()}}
                for rec in records
            ]
            writer = csv.DictWriter(buf, fieldnames=flat[0].keys())
            writer.writeheader()
            writer.writerows(flat)
        content = buf.getvalue()

    if output_path:
        Path(output_path).write_text(content)

    return content


def export_summary(output_path: Optional[str] = None) -> str:
    """
    Export a summary report (event counts + unique users) as JSON.
    """
    from .analytics import event_counts, unique_users
    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "unique_users": unique_users(),
        "event_counts": event_counts(),
    }
    content = json.dumps(summary, indent=2)
    if output_path:
        Path(output_path).write_text(content)
    return content


# Fix missing Optional import
from typing import Optional
