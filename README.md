# pghog 🐿

A lightweight **local event analytics pipeline** built in Python.

Capture user events, run funnel and retention analyses, and export reports — all from your terminal, with zero external dependencies.

Inspired by how [PostHog](https://posthog.com) thinks about event-driven product analytics.

---

## Why

I built this while working on usage dashboards for web products and wanted to understand the mechanics of an event pipeline end to end — capture → storage → query → export — without relying on a hosted service for local prototyping.

It's also a useful reference implementation for the core concepts behind any analytics backend:
- Event ingestion with metadata
- Funnel analysis (ordered user journey tracking)
- Day-N retention cohorts
- Property-level breakdowns

---

## Installation

```bash
git clone https://github.com/kartik1mishra/pghog.git
cd pghog
pip install -e .
```

No external dependencies. Uses Python's built-in `sqlite3` for storage.

---

## Quick Start

```bash
# Capture a few events
pghog capture alice page_view --props '{"page": "/pricing"}'
pghog capture alice signup --props '{"plan": "pro"}'
pghog capture bob page_view --props '{"page": "/home"}'
pghog capture bob signup --props '{"plan": "free"}'
pghog capture alice upgrade --props '{"plan": "pro"}'

# See event counts
pghog counts

# Funnel: how many users go from signup → upgrade?
pghog funnel signup upgrade

# Unique users in last 7 days
pghog users --days 7

# Top pages visited
pghog top-props page_view page

# Export all events to JSON
pghog export --fmt json --out events.json

# Run a full demo with seeded data
pghog demo
```

---

## Demo Output

```
$ pghog demo

🐿  pghog demo — seeding events...

✓ Seeded 312 events for 50 users

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
EVENT COUNTS (last 30 days)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
event           count
--------------  -----
page_view       232
signup          40
view_dashboard  25
upgrade         10

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
UNIQUE USERS: 50

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
FUNNEL: signup → view_dashboard → upgrade
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
step            users  conversion_pct
--------------  -----  --------------
signup          40     100.0
view_dashboard  25     62.5
upgrade         10     25.0

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
TOP PAGES (page_view event)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
value    count
-------  -----
/home    51
/docs    48
/pricing 47
/blog    45
/signup  41
```

---

## Commands

| Command | Description |
|---|---|
| `pghog capture <id> <event> [--props]` | Capture a single event |
| `pghog counts [--days N]` | Event counts by type |
| `pghog users [--days N]` | Unique user count |
| `pghog funnel <e1> <e2> ... [--days N]` | Ordered funnel analysis |
| `pghog retention [--days N]` | Day-N retention cohorts |
| `pghog top-props <event> <key> [--limit N]` | Top property values |
| `pghog export [--fmt json\|csv] [--out file]` | Export raw events |
| `pghog summary [--out file]` | Export analytics summary |
| `pghog flush` | Clear all stored events |
| `pghog demo` | Seed demo data and run full report |

---

## Architecture

```
pghog/
├── capture.py    # Event ingestion → SQLite (UUID, distinct_id, event, properties, timestamp)
├── analytics.py  # Query engine — counts, funnels, retention, property breakdowns
├── export.py     # JSON / CSV export
└── cli.py        # CLI entry point
```

Events are stored locally in `~/.pghog/events.db` (SQLite). The schema is intentionally minimal — one table, indexed on `event`, `distinct_id`, and `timestamp`.

---

## What I Learned Building This

- **Funnel analysis is an ordered set-intersection problem** — the naive approach (just count event occurrences) is wrong. You need to track per-user event sequences and enforce ordering.
- **Retention cohorts need a clear definition** — "returned on day N" vs "returned within day N" gives very different numbers. This implementation uses exact day matching.
- **SQLite is surprisingly capable** for local analytics prototyping — indexed timestamp queries on 100k+ events are fast enough to not need a heavier engine.

---

## Roadmap

- [ ] Session windowing (group events within N-minute windows)
- [ ] Property filter support on all queries (`--where page=/pricing`)
- [ ] Web UI (Flask/FastAPI) for dashboard rendering
- [ ] PostHog API sync (push local events to a PostHog project)

---

## License

MIT
