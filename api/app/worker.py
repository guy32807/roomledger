"""Runs background jobs until stopped. Start as many as you like: python -m app.worker"""

import logging
import signal
import time

import psycopg

from . import db, jobs
from .config import settings

log = logging.getLogger("worker")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="worker: %(message)s")
    signal.signal(signal.SIGTERM, signal.default_int_handler)  # stop cleanly, as with Ctrl+C
    db.pool.open()
    log.info("waiting for jobs")
    try:
        while True:
            try:
                with psycopg.connect(settings.database_url, autocommit=True) as conn:
                    conn.execute("LISTEN jobs")
                    while True:
                        while jobs.run_one():
                            pass
                        # Sleep until there's a message. Look every five seconds anyway, for jobs to try again.
                        for _ in conn.notifies(timeout=5, stop_after=1):
                            pass
            except psycopg.OperationalError:
                log.warning("lost the database; trying again")
                time.sleep(2)
    except KeyboardInterrupt:
        pass
    finally:
        db.pool.close()


if __name__ == "__main__":
    main()
