from concurrent.futures import ThreadPoolExecutor

import pytest
from test_bookings import body, book, free_day  # noqa: F401  (free_day is a fixture)

from app import db, jobs


@pytest.fixture(autouse=True)
def empty_queue(server):
    while jobs.run_one():
        pass


def subjects(client):
    return [e["subject"] for e in client.get("/api/emails").json()]


def waiting():
    with db.pool.connection() as conn:
        return conn.execute("SELECT count(*) AS n FROM jobs WHERE done_at IS NULL").fetchone()["n"]


def test_a_failed_booking_leaves_no_job_behind(ben, cy, free_day):  # noqa: F811
    book(ben, free_day)
    before = waiting()
    assert book(cy, free_day).status_code == 409
    assert waiting() == before == 1


def test_the_first_person_waiting_gets_the_room(ben, cy, sign_in, free_day):  # noqa: F811
    first = book(ben, free_day).json()["id"]
    for who, title in ((cy, "Cy's review"), (sign_in("ana@maple.test"), "Ana's review")):
        assert who.post("/api/waitlist", json=body(who, free_day, title=title)).status_code == 201
    while jobs.run_one():
        pass
    ben.post(f"/api/bookings/{first}/cancel")
    while jobs.run_one():
        pass
    [b] = ben.get(f"/api/day/{free_day}").json()["bookings"]
    assert (b["who"], b["title"]) == ("Cy", "Cy's review")
    assert "Good news: you got Cy's review" in subjects(cy)


def test_joining_the_list_just_after_a_cancellation_still_works(cy, free_day):  # noqa: F811
    cy.post("/api/waitlist", json=body(cy, free_day))
    while jobs.run_one():
        pass
    assert len(cy.get(f"/api/day/{free_day}").json()["bookings"]) == 1


def test_four_workers_share_the_jobs_and_do_each_once(ben):
    me = ben.get("/api/me").json()
    with db.pool.connection() as conn:
        user = conn.execute("SELECT id, org_id FROM users WHERE name = %s", [me["name"]]).fetchone()
        for i in range(40):
            jobs.enqueue(conn, user["org_id"], "email", user_id=user["id"], subject=f"number {i}")

    def work(_):
        done = 0
        while jobs.run_one():
            done += 1
        return done

    with ThreadPoolExecutor(4) as pool:
        done = list(pool.map(work, range(4)))
    sent = [s for s in subjects(ben) if s.startswith("number")]
    assert sum(done) == 40 and len(sent) == len(set(sent)) == 40


def test_a_failing_job_waits_and_keeps_its_reason(server, monkeypatch):
    def broken(conn, org_id):
        conn.execute("INSERT INTO jobs (org_id, kind, payload) VALUES (%s, 'email', '{}')", [org_id])
        raise RuntimeError("mail server is down")

    monkeypatch.setitem(jobs.HANDLERS, "broken", broken)
    with db.pool.connection() as conn:
        org = conn.execute("SELECT id FROM orgs LIMIT 1").fetchone()["id"]
        jobs.enqueue(conn, org, "broken")
    assert jobs.run_one() is True
    assert jobs.run_one() is False  # not tried again straight away, and its half-done work is gone
    with db.pool.connection() as conn:
        job = conn.execute("SELECT * FROM jobs WHERE kind = 'broken'").fetchone()
        assert (job["attempts"], job["last_error"], job["done_at"]) == (1, "mail server is down", None)
        conn.execute("DELETE FROM jobs WHERE kind = 'broken'")
