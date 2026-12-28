"""Applies the SQL files in migrations/ that this database hasn't had yet, in order. Run: python -m app.migrate"""

from pathlib import Path

import psycopg

from .config import settings

FOLDER = Path(__file__).resolve().parent.parent / "migrations"


def migrate(url: str) -> list[str]:
    applied = []
    with psycopg.connect(url, autocommit=True) as conn:
        # Two copies of the app may start together. The second waits here, and then finds nothing left to do.
        conn.execute("SELECT pg_advisory_lock(5544)")
        conn.execute(
            "CREATE TABLE IF NOT EXISTS migrations (name text PRIMARY KEY, applied_at timestamptz DEFAULT now())"
        )
        done = {name for (name,) in conn.execute("SELECT name FROM migrations")}
        for file in sorted(FOLDER.glob("*.sql")):
            if file.name in done:
                continue
            with conn.transaction():  # the change and the note that it happened succeed or fail together
                conn.execute(file.read_text())
                conn.execute("INSERT INTO migrations (name) VALUES (%s)", [file.name])
            applied.append(file.name)
    return applied


if __name__ == "__main__":
    print("Applied:", ", ".join(migrate(settings.owner_url)) or "nothing new")
