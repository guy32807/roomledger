import psycopg
import pytest

from app import auth


def test_only_the_right_password_works(server, ben):
    assert ben.get("/api/me").json()["name"] == "Ben"
    assert server.get("/api/me").status_code == 401
    wrong = server.post("/api/sign-in", json={"email": "ben@maple.test", "password": "guess"})
    nobody = server.post("/api/sign-in", json={"email": "nobody@maple.test", "password": "guess"})
    assert wrong.status_code == nobody.status_code == 401
    assert wrong.json() == nobody.json()  # it doesn't reveal who has an account


def test_a_copied_cookie_stops_working_after_sign_out(ben, server):
    token = ben.cookies["session"]
    ben.post("/api/sign-out")
    assert server.get("/api/me", headers={"Cookie": f"session={token}"}).status_code == 401


def test_the_database_never_holds_a_password_or_a_token(owner_url, ben):
    with psycopg.connect(owner_url) as conn:
        stored = str(conn.execute("SELECT array_agg(password_hash) FROM users").fetchone())
        tokens = [bytes(t) for (t,) in conn.execute("SELECT token_hash FROM sessions")]
    assert "practice-only" not in stored
    assert ben.cookies["session"].encode() not in tokens


def test_two_equal_passwords_look_different():
    a, b = auth.hash_password("same"), auth.hash_password("same")
    assert a != b and auth.check_password("same", a) and not auth.check_password("other", a)


@pytest.mark.parametrize(
    "bad",
    [
        "INSERT INTO rooms (org_id, name, seats) SELECT id, 'Closet', 0 FROM orgs",
        "INSERT INTO rooms (org_id, name, seats, opens, closes) SELECT id, 'Late', 4, '18:00', '09:00' FROM orgs",
        "INSERT INTO rooms (org_id, name, seats) VALUES (gen_random_uuid(), 'Nowhere', 4)",
        "UPDATE users SET role = 'king'",
        "INSERT INTO users (org_id, email, name, password_hash) "
        "SELECT id, 'BEN@maple.test', 'B', 'x' FROM orgs LIMIT 1",
    ],
    ids=["no seats", "closes before it opens", "unknown company", "unknown role", "same email in capitals"],
)
def test_the_database_refuses_bad_rows(owner_url, bad):
    with psycopg.connect(owner_url) as conn, pytest.raises(psycopg.errors.IntegrityError):
        conn.execute(bad)
