from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from itertools import count
from uuid import uuid4

import psycopg
import pytest

from app import db

_days = count(30)


@pytest.fixture
def free_day():
    """A day that no other test uses."""
    return (date.today() + timedelta(days=next(_days))).isoformat()


def body(client, day, at="09:00", minutes=60, room=0, **more):
    rooms = client.get("/api/rooms").json()
    return {
        "room_id": rooms[room]["id"], "title": "Planning", "start": f"{day}T{at}", "minutes": minutes,
        "request_key": str(uuid4()),
    } | more  # fmt: skip


def book(client, day, **more):
    return client.post("/api/bookings", json=body(client, day, **more))


def test_twenty_people_click_at_once_and_one_wins(ben, free_day):
    bodies = [body(ben, free_day) for _ in range(20)]
    with ThreadPoolExecutor(20) as pool:
        codes = sorted(pool.map(lambda b: ben.post("/api/bookings", json=b).status_code, bodies))
    assert codes == [201] + [409] * 19
    assert len(ben.get(f"/api/day/{free_day}").json()["bookings"]) == 1


def test_touching_is_fine_and_overlapping_is_not(ben, cy, free_day):
    assert book(ben, free_day, at="09:00").status_code == 201
    assert book(cy, free_day, at="10:00").status_code == 201
    assert book(cy, free_day, at="09:30").status_code == 409
    assert book(cy, free_day, at="09:30", room=1).status_code == 201


def test_the_same_click_twice_books_once(ben, free_day):
    same = body(ben, free_day)
    first, second = (ben.post("/api/bookings", json=same) for _ in range(2))
    assert first.json() == second.json() and second.status_code == 201


def test_only_the_owner_or_a_manager_can_cancel(ben, cy, sign_in, free_day):
    one, two = book(ben, free_day).json()["id"], book(ben, free_day, at="11:00").json()["id"]
    assert cy.post(f"/api/bookings/{one}/cancel").status_code == 409
    assert ben.post(f"/api/bookings/{one}/cancel").status_code == 200
    assert ben.post(f"/api/bookings/{one}/cancel").status_code == 409
    assert sign_in("ana@maple.test").post(f"/api/bookings/{two}/cancel").status_code == 200
    assert book(cy, free_day).status_code == 201  # the time is free again


@pytest.mark.parametrize(
    "change, words",
    [
        ({"at": "07:30"}, "closed"),
        ({"at": "17:30"}, "closed"),
        ({"day": "2020-01-06"}, "passed"),
        ({"at": "09:10"}, "half hour"),
        ({"title": "   "}, "title"),
    ],
)
def test_bad_requests_are_explained(ben, free_day, change, words):
    r = book(ben, change.pop("day", free_day), **change)
    assert r.status_code == 422 and words in str(r.json()["detail"])


def test_another_companys_room_does_not_exist(ben, dina, free_day):
    theirs = dina.get("/api/rooms").json()[0]["id"]
    assert book(ben, free_day, room_id=theirs).status_code == 404


def test_the_hour_that_the_clocks_skip_is_refused(owner_url, ben):
    spring = next(d for d in (date(date.today().year + 1, 3, 8 + i) for i in range(7)) if d.weekday() == 6)
    with psycopg.connect(owner_url) as conn:
        conn.execute("UPDATE rooms SET opens = '00:00' WHERE name = 'Birch'")
    try:
        r = book(ben, spring.isoformat(), at="02:30")
        assert r.status_code == 422 and "clocks" in r.json()["detail"]
        # 1:00 to 4:00 on the clock is only two hours that night, so three hours end at 5:00.
        assert book(ben, spring.isoformat(), at="01:00", minutes=180).status_code == 201
        assert ben.get(f"/api/day/{spring}").json()["bookings"][0]["ends"] == "05:00"
    finally:
        with psycopg.connect(owner_url) as conn:
            conn.execute("UPDATE rooms SET opens = '08:00' WHERE name = 'Birch'")


def test_the_day_is_the_companys_day(dina, free_day):
    book(dina, free_day, at="08:00")
    [b] = dina.get(f"/api/day/{free_day}").json()["bookings"]
    assert (b["starts"], b["ends"], b["who"], b["mine"]) == ("08:00", "09:00", "Dina", True)
    with db.pool.connection() as conn:
        assert conn.execute("SELECT count(*) AS n FROM bookings").fetchone()["n"] == 0  # hidden without a company
