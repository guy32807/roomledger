"""A job queue in PostgreSQL. A job is saved in the same transaction as the booking, so neither exists without the
other: no email for a booking that failed, and no booking without its email."""

import logging
from uuid import UUID

from psycopg import Connection
from psycopg.errors import ExclusionViolation
from psycopg.types.json import Jsonb

from . import db

log = logging.getLogger("worker")
MAX_ATTEMPTS = 5


def enqueue(conn: Connection, org_id: UUID, kind: str, **payload) -> None:
    payload = {k: str(v) for k, v in payload.items()}
    conn.execute("INSERT INTO jobs (org_id, kind, payload) VALUES (%s, %s, %s)", [org_id, kind, Jsonb(payload)])
    conn.execute("SELECT pg_notify('jobs', '')")  # wakes the worker when this transaction commits


def email(conn: Connection, org_id: UUID, user_id: str, subject: str) -> None:
    conn.execute("INSERT INTO emails (org_id, user_id, subject) VALUES (%s, %s, %s)", [org_id, user_id, subject])


def fill_gap(conn: Connection, org_id: UUID, room_id: str, start: str, stop: str) -> None:
    """Offers a free time to the waiting list, first come, first served."""
    waiting = conn.execute(
        """
        SELECT id, user_id, title, during FROM waitlist
        WHERE room_id = %s AND booking_id IS NULL AND during && tstzrange(%s, %s) AND lower(during) > now()
        ORDER BY id FOR UPDATE
        """,
        [room_id, start, stop],
    ).fetchall()
    for w in waiting:
        try:
            with conn.transaction():  # a savepoint: if this one doesn't fit, only this attempt is undone
                booking = conn.execute(
                    """
                    INSERT INTO bookings (org_id, room_id, user_id, title, during, request_key)
                    VALUES (%s, %s, %s, %s, %s, gen_random_uuid()) RETURNING id
                    """,
                    [org_id, room_id, w["user_id"], w["title"], w["during"]],
                ).fetchone()
        except ExclusionViolation:
            continue
        conn.execute("UPDATE waitlist SET booking_id = %s WHERE id = %s", [booking["id"], w["id"]])
        email(conn, org_id, w["user_id"], f"Good news: you got {w['title']}")


HANDLERS = {"email": email, "fill_gap": fill_gap}

# SKIP LOCKED is what makes a table work as a queue: a second worker takes the next job instead of waiting for this one.
CLAIM = """
    SELECT id, org_id, kind, payload, attempts FROM jobs
    WHERE done_at IS NULL AND run_at <= now() AND attempts < %s
    ORDER BY run_at, id LIMIT 1 FOR UPDATE SKIP LOCKED
"""


def run_one() -> bool:
    """Runs the next job, if there is one. If the worker dies halfway, PostgreSQL undoes the work and frees the job."""
    with db.pool.connection() as conn:
        job = conn.execute(CLAIM, [MAX_ATTEMPTS]).fetchone()
        if job is None:
            return False
        try:
            with conn.transaction():
                conn.execute("SELECT set_config('app.org_id', %s, true)", [str(job["org_id"])])
                HANDLERS[job["kind"]](conn, job["org_id"], **job["payload"])
            conn.execute("UPDATE jobs SET done_at = now(), attempts = attempts + 1 WHERE id = %s", [job["id"]])
        except Exception as e:  # one bad job must not stop the others
            log.exception("Job %s failed", job["id"])
            # Wait longer after each failure: 2, 4, 8 and then 16 seconds.
            conn.execute(
                "UPDATE jobs SET attempts = attempts + 1, last_error = %s, run_at = now() + %s * interval '1 second' "
                "WHERE id = %s",
                [str(e)[:500], 2 ** (job["attempts"] + 1), job["id"]],
            )
    return True
