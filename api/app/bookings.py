"""The rules for booking a room, with no knowledge of HTTP. Every function runs inside db.as_user()."""

from datetime import date, datetime, timedelta
from uuid import UUID

from psycopg import Connection
from psycopg.errors import ExclusionViolation
from pydantic import BaseModel, Field, field_validator

from . import jobs


class Problem(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


class BookingIn(BaseModel):
    room_id: UUID
    title: str = Field(min_length=1, max_length=80)
    start: datetime = Field(description="Local time at the company, with no time zone")
    minutes: int = Field(ge=30, le=480, multiple_of=30)
    request_key: UUID = Field(description="Made once per click. Sending it again can't book twice.")

    @field_validator("title")
    @classmethod
    def tidy(cls, title: str) -> str:
        if not title.strip():
            raise ValueError("Give the booking a title.")
        return title.strip()

    @field_validator("start")
    @classmethod
    def local(cls, start: datetime) -> datetime:
        if start.tzinfo or start.minute % 30 or start.second or start.microsecond:
            raise ValueError("Start on the hour or half hour, in local time.")
        return start


# People speak in local time, and the database compares moments. PostgreSQL converts, and knows about clock changes.
# Converting there and back finds times that don't exist, such as 2:30 on the night the clocks go forward.
CHECK_SLOT = """
    SELECT r.name AS room,
           tstzrange(t.start, t.start + %(length)s) AS during,
           (t.start AT TIME ZONE o.timezone) = %(start)s AS exists,
           %(start)s::time >= r.opens
             AND %(start)s + %(length)s <= %(start)s::date + r.closes AS open,
           t.start > now() AS future
    FROM rooms r
    JOIN orgs o ON o.id = r.org_id
    CROSS JOIN LATERAL (SELECT %(start)s AT TIME ZONE o.timezone AS start) t
    WHERE r.id = %(room)s
"""


def check_slot(conn: Connection, b: BookingIn) -> dict:
    slot = conn.execute(
        CHECK_SLOT, {"start": b.start, "length": timedelta(minutes=b.minutes), "room": b.room_id}
    ).fetchone()
    if slot is None:
        raise Problem(404, "Room not found.")  # also the answer for another company's room
    if not slot["exists"]:
        raise Problem(422, "That time doesn't exist, because the clocks change that night.")
    if not slot["future"]:
        raise Problem(422, "That time has already passed.")
    if not slot["open"]:
        raise Problem(422, f"{slot['room']} is closed at that time.")
    return slot


def create(conn: Connection, user: dict, b: BookingIn) -> dict:
    slot = check_slot(conn, b)
    try:
        # There's no "is it free?" question first: two people could both hear yes. We insert, and the database decides.
        row = conn.execute(
            """
            INSERT INTO bookings (org_id, room_id, user_id, title, during, request_key)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (user_id, request_key) DO NOTHING
            RETURNING id
            """,
            [user["org_id"], b.room_id, user["id"], b.title, slot["during"], b.request_key],
        ).fetchone()
    except ExclusionViolation:
        raise Problem(409, "Someone has just booked that time.") from None
    if row is None:  # the same click arrived twice, so give the first answer again
        return conn.execute(
            "SELECT id FROM bookings WHERE user_id = %s AND request_key = %s", [user["id"], b.request_key]
        ).fetchone()
    jobs.enqueue(conn, user["org_id"], "email", user_id=user["id"], subject=f"Booked: {b.title} in {slot['room']}")
    return row


def cancel(conn: Connection, user: dict, booking_id: UUID) -> None:
    row = conn.execute(
        """
        UPDATE bookings SET status = 'cancelled'
        WHERE id = %s AND status = 'confirmed' AND upper(during) > now() AND (user_id = %s OR %s)
        RETURNING room_id, user_id, title, lower(during) AS start, upper(during) AS stop
        """,
        [booking_id, user["id"], user["role"] == "manager"],
    ).fetchone()
    if row is None:
        raise Problem(409, "This booking can't be cancelled. It may be over, already cancelled or someone else's.")
    jobs.enqueue(conn, user["org_id"], "email", user_id=row["user_id"], subject=f"Cancelled: {row['title']}")
    jobs.enqueue(
        conn, user["org_id"], "fill_gap", room_id=row["room_id"], start=row["start"].isoformat(),
        stop=row["stop"].isoformat(),
    )  # fmt: skip


def join_waitlist(conn: Connection, user: dict, b: BookingIn) -> None:
    slot = check_slot(conn, b)
    conn.execute(
        """
        INSERT INTO waitlist (org_id, room_id, user_id, title, during) VALUES (%s, %s, %s, %s, %s)
        ON CONFLICT (user_id, room_id, during) DO NOTHING
        """,
        [user["org_id"], b.room_id, user["id"], b.title, slot["during"]],
    )
    # The time may have become free a moment ago, before this person was on the list. Look once more.
    during = slot["during"]
    jobs.enqueue(
        conn, user["org_id"], "fill_gap", room_id=b.room_id, start=during.lower.isoformat(),
        stop=during.upper.isoformat(),
    )  # fmt: skip


def day(conn: Connection, user: dict, on: date) -> dict:
    """Everything the calendar needs for one day, in the company's local time."""
    rooms = conn.execute(
        "SELECT id, name, seats, to_char(opens, 'HH24:MI') AS opens, to_char(closes, 'HH24:MI') AS closes "
        "FROM rooms ORDER BY seats, name"
    ).fetchall()
    bookings = conn.execute(
        """
        SELECT b.id, b.room_id, b.title, u.name AS who, b.user_id = %(user)s AS mine,
               to_char(lower(b.during) AT TIME ZONE %(tz)s, 'HH24:MI') AS starts,
               to_char(upper(b.during) AT TIME ZONE %(tz)s, 'HH24:MI') AS ends
        FROM bookings b JOIN users u ON u.id = b.user_id
        WHERE b.status = 'confirmed'
          AND b.during && tstzrange(%(on)s::timestamp AT TIME ZONE %(tz)s, (%(on)s + 1)::timestamp AT TIME ZONE %(tz)s)
        ORDER BY lower(b.during)
        """,
        {"user": user["id"], "tz": user["timezone"], "on": on},
    ).fetchall()
    return {"day": on, "rooms": rooms, "bookings": bookings}
