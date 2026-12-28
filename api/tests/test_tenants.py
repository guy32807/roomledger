import psycopg
import pytest

from app import db
from app.config import settings


def test_each_company_sees_only_its_own_rooms(ben, dina):
    assert [r["name"] for r in ben.get("/api/rooms").json()] == ["Birch", "Cedar", "Willow"]
    assert [r["name"] for r in dina.get("/api/rooms").json()] == ["Anchor", "Beacon"]


def test_forgetting_to_say_who_asks_shows_nothing(server):
    with db.pool.connection() as conn:
        assert conn.execute("SELECT * FROM rooms").fetchall() == []


def test_the_setting_does_not_leak_to_the_next_request(server, monkeypatch):
    monkeypatch.setattr(db, "pool", db.make_pool(settings.database_url, size=1))
    db.pool.open()
    with db.pool.connection() as conn:
        org = conn.execute("SELECT id FROM orgs LIMIT 1").fetchone()["id"]
    with db.as_user(org, None) as conn:
        assert conn.execute("SELECT * FROM rooms").fetchall()
        same = conn.info.backend_pid
    with db.pool.connection() as conn:
        assert conn.info.backend_pid == same  # the only connection, used again
        assert conn.execute("SELECT * FROM rooms").fetchall() == []
    db.pool.close()


def test_a_row_for_another_company_is_refused(server):
    with db.pool.connection() as conn:
        mine, other = (r["id"] for r in conn.execute("SELECT id FROM orgs LIMIT 2").fetchall())
    with pytest.raises(psycopg.errors.InsufficientPrivilege), db.as_user(mine, None) as conn:
        conn.execute("INSERT INTO rooms (org_id, name, seats) VALUES (%s, 'Spy', 2)", [other])


def test_the_app_cannot_change_tables_or_switch_off_security(server):
    for sql in ("CREATE TABLE x (id int)", "DROP TABLE rooms", "ALTER TABLE rooms DISABLE ROW LEVEL SECURITY"):
        with pytest.raises(psycopg.errors.InsufficientPrivilege), db.pool.connection() as conn:
            conn.execute(sql)
