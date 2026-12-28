"""Measures two queries with 200,000 rows each, in a temporary database. Run: python -m app.speed"""

import time

import psycopg

from .config import settings
from .migrate import migrate
from .seed import seed

NAME = "roomledger_speed"
FILL_BOOKINGS = """
    INSERT INTO bookings (org_id, room_id, user_id, title, during, request_key)
    SELECT r.org_id, r.id, u.id, 'Meeting ' || n, tstzrange(t.start, t.start + interval '1 hour'), gen_random_uuid()
    FROM rooms r
    JOIN LATERAL (SELECT id FROM users WHERE org_id = r.org_id LIMIT 1) u ON true
    CROSS JOIN generate_series(0, 39999) AS n
    CROSS JOIN LATERAL (SELECT timestamptz '2015-01-01' + n * interval '2 hours' AS start) t
"""
# Ben has 40 messages, all old. For a busy person the newest 50 are found at once, with or without an index.
# Test with the awkward case, not the typical one.
FILL_EMAILS = """
    INSERT INTO emails (org_id, user_id, subject)
    SELECT u.org_id, u.id, 'Message ' || n
    FROM generate_series(1, 50000) AS n CROSS JOIN users u
    WHERE u.name <> 'Ben' OR n <= 40
    ORDER BY u.name = 'Ben' DESC
"""
ONE_DAY = """
    SELECT * FROM bookings
    WHERE org_id = (SELECT id FROM orgs WHERE name = 'Maple Works') AND status = 'confirmed'
      AND during && tstzrange('2020-06-01', '2020-06-02')
"""
# The app sends the person's id, so the planner knows whose messages it needs. A subquery here would hide that.
MY_MESSAGES = "SELECT * FROM emails WHERE user_id = '{ben}' ORDER BY id DESC LIMIT 50"


def measure(conn: psycopg.Connection, title: str, query: str) -> None:
    conn.execute(query)  # once to warm up, so every try is fair
    started = time.perf_counter()
    for _ in range(20):
        conn.execute(query)
    print(f"\n{title}: {(time.perf_counter() - started) / 20 * 1000:.2f} ms")
    for (line,) in conn.execute("EXPLAIN (ANALYZE, COSTS OFF, TIMING OFF, SUMMARY OFF) " + query):
        if "Scan" in line or "Removed" in line:
            print("   ", line.strip())


def main() -> None:
    url = settings.owner_url.rsplit("/", 1)[0] + f"/{NAME}"
    with psycopg.connect(settings.owner_url, autocommit=True) as server:
        server.execute(f"DROP DATABASE IF EXISTS {NAME}")
        server.execute(f"CREATE DATABASE {NAME}")
        try:
            migrate(url)
            seed(url)
            with psycopg.connect(url, autocommit=True) as conn:
                conn.execute("ALTER TABLE bookings DISABLE TRIGGER USER")  # no history for invented rows
                conn.execute(FILL_BOOKINGS)
                conn.execute("DROP INDEX IF EXISTS emails_mine")
                conn.execute(FILL_EMAILS)
                conn.execute("ANALYZE")
                measure(conn, "One day on the calendar", ONE_DAY)
                ben = conn.execute("SELECT id FROM users WHERE name = 'Ben'").fetchone()[0]
                messages = MY_MESSAGES.format(ben=ben)
                measure(conn, "My messages, without an index", messages)
                conn.execute("CREATE INDEX emails_mine ON emails (user_id, id DESC)")
                measure(conn, "My messages, with an index", messages)
        finally:
            server.execute(f"DROP DATABASE IF EXISTS {NAME} WITH (FORCE)")


if __name__ == "__main__":
    main()
