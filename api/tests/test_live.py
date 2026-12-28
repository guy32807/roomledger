import asyncio

import psycopg

from app import live
from app.config import settings


def test_only_the_right_company_hears_about_a_change(owner_url):
    async def scenario():
        listener = asyncio.create_task(live.listen())
        async with await psycopg.AsyncConnection.connect(settings.owner_url, autocommit=True):
            pass  # the server answers
        maple, harbor = live.stream("maple"), live.stream("harbor")
        assert (await anext(maple)).startswith(":") and (await anext(harbor)).startswith(":")
        await asyncio.sleep(0.5)  # let the listener connect; it wakes everyone once when it does
        for stream in (maple, harbor):
            assert "changed" in await asyncio.wait_for(anext(stream), 2)
        async with await psycopg.AsyncConnection.connect(settings.database_url, autocommit=True) as conn:
            for _ in range(10):
                await conn.execute("SELECT pg_notify('bookings', 'maple')")
        await asyncio.sleep(0.2)
        heard, silent = asyncio.create_task(anext(maple)), asyncio.create_task(anext(harbor))
        assert "changed" in await asyncio.wait_for(heard, 2)
        await asyncio.sleep(0.3)
        assert not silent.done()
        silent.cancel()
        listener.cancel()

    asyncio.run(scenario())
    live.watchers.clear()
