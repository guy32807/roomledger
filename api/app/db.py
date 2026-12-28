from collections.abc import Iterator
from contextlib import contextmanager

from psycopg import Connection
from psycopg.rows import DictRow, dict_row
from psycopg_pool import ConnectionPool

from .config import settings


def make_pool(url: str, size: int = 10) -> ConnectionPool:
    # Opening a connection is slow, so keep a few open. Give up on a query after five seconds.
    options = {"row_factory": dict_row, "options": "-c statement_timeout=5000"}
    return ConnectionPool(url, kwargs=options, min_size=1, max_size=size, open=False)


pool = make_pool(settings.database_url)


@contextmanager
def as_user(org_id: str, user_id: str | None) -> Iterator[Connection[DictRow]]:
    """One transaction for one company. It commits at the end, or undoes everything if there's an error."""
    with pool.connection() as conn:
        # "true" keeps the setting inside this transaction, so it can't follow the connection to the next request.
        conn.execute(
            "SELECT set_config('app.org_id', %s, true), set_config('app.user_id', %s, true)",
            [str(org_id), str(user_id or "")],
        )
        yield conn
