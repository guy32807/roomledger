from datetime import date, timedelta

import psycopg
import pytest
from test_bookings import book, free_day  # noqa: F401  (free_day is a fixture)

from app import db


def next_monday() -> date:
    soon = date.today() + timedelta(days=14)
    return soon + timedelta(days=(7 - soon.weekday()) % 7)


def test_usage_counts_quiet_rooms_too(dina):
    monday = next_monday()
    book(dina, monday.isoformat(), minutes=300)
    rows = dina.get(f"/api/usage?first={monday}&last={monday + timedelta(days=6)}").json()
    # Five hours booked out of ten hours a day for five working days.
    assert rows[0] == {"room": "Anchor", "bookings": 1, "hours": 5.0, "share": 0.1, "busiest": "Monday"}
    assert rows[1] == {"room": "Beacon", "bookings": 0, "hours": 0.0, "share": 0.0, "busiest": None}


def test_members_cannot_see_reports(ben):
    assert ben.get("/api/history").status_code == 403


def test_history_records_who_did_what_and_cannot_be_changed(sign_in, ben, free_day):  # noqa: F811
    booking = book(ben, free_day, title="Secret party").json()["id"]
    ana = sign_in("ana@maple.test")
    ana.post(f"/api/bookings/{booking}/cancel")
    newest = [(h["action"], h["who"], h["title"]) for h in ana.get("/api/history").json()[:2]]
    assert newest == [("cancelled", "Ana", "Secret party"), ("booked", "Ben", "Secret party")]
    for sql in ("DELETE FROM history", "UPDATE history SET action = 'x'"):
        with pytest.raises(psycopg.errors.InsufficientPrivilege), db.pool.connection() as conn:
            conn.execute(sql)


def test_search_understands_word_forms_and_stays_inside_the_company(ben, dina, free_day):  # noqa: F811
    book(ben, free_day, title="Budgets for spring")
    assert [r["title"] for r in ben.get("/api/search?q=budgeting").json()] == ["Budgets for spring"]
    assert ben.get("/api/search?q=budget -spring").json() == []
    assert dina.get("/api/search?q=budget").json() == []
