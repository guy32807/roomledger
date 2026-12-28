"""Tells open browsers that something changed. One database connection listens for this whole process, however many
people are watching. PostgreSQL passes the message on, so it works with several copies of the API too."""

import asyncio
from collections import defaultdict
from collections.abc import AsyncIterator

import psycopg

from .config import settings

watchers: dict[str, set[asyncio.Event]] = defaultdict(set)


async def listen() -> None:
    while True:
        try:
            async with await psycopg.AsyncConnection.connect(settings.database_url, autocommit=True) as conn:
                await conn.execute("LISTEN bookings")
                for org in list(watchers):  # messages may have been missed while disconnected
                    _wake(org)
                async for message in conn.notifies():
                    _wake(message.payload)
        except psycopg.OperationalError:
            await asyncio.sleep(1)


def _wake(org: str) -> None:
    for event in watchers.get(org, ()):
        event.set()


async def stream(org: str) -> AsyncIterator[str]:
    """Server-sent events. An Event is only on or off, so ten quick changes make one message, and none pile up."""
    changed = asyncio.Event()
    watchers[org].add(changed)
    try:
        yield ": connected\n\n"
        while True:
            try:
                await asyncio.wait_for(changed.wait(), timeout=15)
                changed.clear()
                yield "event: changed\ndata: {}\n\n"
            except TimeoutError:
                yield ": still here\n\n"  # stops proxies from closing a quiet connection
    finally:
        watchers[org].discard(changed)
        if not watchers[org]:
            del watchers[org]
