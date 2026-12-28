"""Questions for managers. PostgreSQL does the work, and Python only passes on the answer."""

from datetime import date

from psycopg import Connection

# generate_series makes a row for every day, so quiet days count too. A plain join would hide them.
USAGE = """
    WITH open_hours AS (
        SELECT r.id, r.name, count(*) * extract(epoch FROM r.closes - r.opens) / 3600 AS hours
        FROM rooms r
        CROSS JOIN generate_series(%(first)s::date, %(last)s::date, interval '1 day') AS d(day)
        WHERE extract(isodow FROM d.day) < 6
        GROUP BY r.id
    ),
    booked AS (
        SELECT room_id, count(*) AS bookings,
               sum(extract(epoch FROM upper(during) - lower(during))) / 3600 AS hours,
               mode() WITHIN GROUP (ORDER BY to_char(lower(during) AT TIME ZONE %(tz)s, 'FMDay')) AS busiest
        FROM bookings
        WHERE status = 'confirmed'
          AND lower(during) >= %(first)s::timestamp AT TIME ZONE %(tz)s
          AND lower(during) < (%(last)s::date + 1)::timestamp AT TIME ZONE %(tz)s
        GROUP BY room_id
    )
    SELECT o.name AS room, coalesce(b.bookings, 0) AS bookings, coalesce(b.hours, 0)::float AS hours,
           coalesce(b.hours / nullif(o.hours, 0), 0)::float AS share, b.busiest
    FROM open_hours o LEFT JOIN booked b ON b.room_id = o.id
    ORDER BY share DESC, room
"""


def usage(conn: Connection, tz: str, first: date, last: date) -> list[dict]:
    return conn.execute(USAGE, {"tz": tz, "first": first, "last": last}).fetchall()


def history(conn: Connection, tz: str) -> list[dict]:
    return conn.execute(
        """
        SELECT h.id, h.action, h.details->>'title' AS title, coalesce(u.name, 'Waiting list') AS who,
               to_char(h.at AT TIME ZONE %s, 'Mon FMDD, HH24:MI') AS at
        FROM history h LEFT JOIN users u ON u.id = h.user_id
        ORDER BY h.id DESC LIMIT 50
        """,
        [tz],
    ).fetchall()


def search(conn: Connection, tz: str, words: str) -> list[dict]:
    """websearch_to_tsquery accepts whatever people type, including quotes and a minus sign."""
    return conn.execute(
        """
        SELECT b.id, b.title, r.name AS room, u.name AS who, (lower(b.during) AT TIME ZONE %(tz)s)::date AS day,
               to_char(lower(b.during) AT TIME ZONE %(tz)s, 'HH24:MI') AS starts
        FROM bookings b JOIN rooms r ON r.id = b.room_id JOIN users u ON u.id = b.user_id
        WHERE b.status = 'confirmed' AND b.search @@ websearch_to_tsquery('english', %(words)s)
        ORDER BY lower(b.during) DESC LIMIT 20
        """,
        {"tz": tz, "words": words},
    ).fetchall()
