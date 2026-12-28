"""Two invented companies to practise with. Run: python -m app.seed"""

import psycopg

from .auth import hash_password
from .config import settings

PASSWORD = "practice-only"
COMPANIES = [
    (
        "Maple Works",
        "America/New_York",
        [("ana@maple.test", "Ana", "manager"), ("ben@maple.test", "Ben", "member"), ("cy@maple.test", "Cy", "member")],
        [("Birch", 4), ("Cedar", 8), ("Willow", 16)],
    ),
    (
        "Harbor Labs",
        "Europe/Paris",
        [("dina@harbor.test", "Dina", "manager"), ("eli@harbor.test", "Eli", "member")],
        [("Anchor", 6), ("Beacon", 12)],
    ),
]


def seed(url: str) -> bool:
    with psycopg.connect(url) as conn:
        if conn.execute("SELECT 1 FROM orgs LIMIT 1").fetchone():
            return False
        for name, timezone, people, rooms in COMPANIES:
            row = conn.execute("INSERT INTO orgs (name, timezone) VALUES (%s, %s) RETURNING id", [name, timezone])
            org = row.fetchone()[0]
            for email, person, role in people:
                conn.execute(
                    "INSERT INTO users (org_id, email, name, role, password_hash) VALUES (%s, %s, %s, %s, %s)",
                    [org, email, person, role, hash_password(PASSWORD)],
                )
            for room, seats in rooms:
                conn.execute("INSERT INTO rooms (org_id, name, seats) VALUES (%s, %s, %s)", [org, room, seats])
    return True


if __name__ == "__main__":
    print("Added two companies" if seed(settings.owner_url) else "Sample data is already there")
