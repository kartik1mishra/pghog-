"""
pghog/capture.py
Event capture and local storage engine.
"""

import json
import uuid
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

DB_PATH = Path.home() / ".pghog" / "events.db"


def _get_conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("""
        CREATE TABLE IF NOT EXISTS events (
            id          TEXT PRIMARY KEY,
            distinct_id TEXT NOT NULL,
            event       TEXT NOT NULL,
            properties  TEXT,
            timestamp   TEXT NOT NULL
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_event      ON events(event)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_distinct   ON events(distinct_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_timestamp  ON events(timestamp)")
    conn.commit()
    return conn


def capture(
    distinct_id: str,
    event: str,
    properties: Optional[dict] = None,
    timestamp: Optional[datetime] = None,
) -> str:
    """
    Capture a single event and persist it locally.

    Args:
        distinct_id: Unique identifier for the user/session.
        event:       Event name e.g. 'page_view', 'button_click'.
        properties:  Arbitrary key-value metadata.
        timestamp:   Defaults to now (UTC).

    Returns:
        The UUID of the stored event.
    """
    event_id = str(uuid.uuid4())
    ts = (timestamp or datetime.now(timezone.utc)).isoformat()
    props = json.dumps(properties or {})

    with _get_conn() as conn:
        conn.execute(
            "INSERT INTO events (id, distinct_id, event, properties, timestamp) VALUES (?,?,?,?,?)",
            (event_id, distinct_id, event, props, ts),
        )
    return event_id


def capture_batch(events: list[dict]) -> list[str]:
    """
    Capture multiple events in a single transaction.

    Each dict should have keys: distinct_id, event, and optionally properties, timestamp.
    """
    ids = []
    rows = []
    for e in events:
        event_id = str(uuid.uuid4())
        ts = (e.get("timestamp") or datetime.now(timezone.utc)).isoformat()
        rows.append((
            event_id,
            e["distinct_id"],
            e["event"],
            json.dumps(e.get("properties") or {}),
            ts,
        ))
        ids.append(event_id)

    with _get_conn() as conn:
        conn.executemany(
            "INSERT INTO events (id, distinct_id, event, properties, timestamp) VALUES (?,?,?,?,?)",
            rows,
        )
    return ids


def flush(confirm: bool = False) -> int:
    """Delete all stored events. Returns count of deleted rows."""
    with _get_conn() as conn:
        count = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
        if confirm:
            conn.execute("DELETE FROM events")
    return count
