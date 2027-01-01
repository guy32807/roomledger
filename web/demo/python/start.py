"""Starts RoomLedger inside a page: its own API, rules, jobs and live updates, next to its own PostgreSQL."""

import asyncio
import hashlib
import json
import sys
import types
from datetime import timedelta
from uuid import uuid4

import database
import demo_host
from pydantic import BaseModel
from pyodide.ffi import to_js


def module(name: str, **has) -> types.ModuleType:
    made = sys.modules[name] = types.ModuleType(name)
    made.__path__ = []
    for key, value in has.items():
        setattr(made, key, value)
    if "." in name:
        above, _, last = name.rpartition(".")
        setattr(sys.modules[above], last, made)
    return made


errors = {k: v for k, v in vars(database).items() if isinstance(v, type) and issubclass(v, Exception)}
module(
    "psycopg", connect=database.Connection, AsyncConnection=database.Listener, Connection=database.Connection, **errors
)
module("psycopg.errors", **errors)
module("psycopg.rows", dict_row=dict, DictRow=dict)
module("psycopg.types")
module("psycopg.types.json", Jsonb=database.Jsonb)
module("psycopg_pool", ConnectionPool=database.ConnectionPool)
module("pydantic_settings", BaseSettings=BaseModel, SettingsConfigDict=lambda **_: {})


def scrypt(password: bytes, *, salt: bytes, n: int, r: int, p: int, maxmem: int = 0) -> bytes:
    """Python has no scrypt of its own here."""
    return demo_host.scrypt(to_js(password), to_js(salt), n, r, p).to_bytes()


hashlib.scrypt = scrypt

import starlette.concurrency  # noqa: E402


async def here(work, *args, **kwargs):
    """FastAPI gives ordinary functions a thread of their own, and a page has none to give."""
    return work(*args, **kwargs)


starlette.concurrency.run_in_threadpool = here

from app import jobs, live, seed  # noqa: E402
from app.main import app  # noqa: E402
from app.migrate import migrate  # noqa: E402

OWNER = "postgresql://roomledger@page/roomledger"
# Who, room, days from today, start, minutes, title.
EXAMPLES = [
    ("ben@maple.test", "Cedar", 1, "09:00", 90, "Design review"),
    ("ana@maple.test", "Birch", 1, "10:00", 60, "Budget for spring"),
    ("cy@maple.test", "Willow", 1, "13:00", 120, "Training day"),
    ("ana@maple.test", "Cedar", 1, "14:00", 60, "Hiring"),
    ("ben@maple.test", "Birch", 1, "15:30", 30, "Call with a supplier"),
    ("cy@maple.test", "Cedar", 2, "11:00", 60, "Planning"),
    ("ben@maple.test", "Willow", 3, "09:30", 120, "Product demo"),
    ("ana@maple.test", "Birch", 6, "13:00", 60, "Budget check"),
    ("dina@harbor.test", "Anchor", 1, "10:00", 90, "Lab planning"),
    ("eli@harbor.test", "Beacon", 1, "14:00", 120, "Safety training"),
]
# Cy also wants Ben's time, so Cy gets it if Ben cancels.
WAITING = ("cy@maple.test", "Cedar", 1, "09:00", 60, "Sprint planning")


class Demo:
    def __init__(self):
        self.open = {}

    def prepare(self) -> None:
        migrate(OWNER)
        seed.seed(OWNER)

    async def begin(self) -> None:
        self.prepare()
        self.tasks = [asyncio.create_task(live.listen()), asyncio.create_task(self.work())]
        await asyncio.sleep(0)
        await self.examples()

    async def work(self) -> None:
        """app/worker.py, without a process of its own."""
        async with database.Listener() as conn:
            await conn.execute("LISTEN jobs")
            while True:
                while jobs.run_one():
                    await asyncio.sleep(0)
                try:
                    await asyncio.wait_for(conn.heard.get(), 5)
                except TimeoutError:
                    pass

    async def ask(self, method, address, body="", session="", tell=None, number=0) -> str:
        """One request to the real API. `tell` gets each piece of an answer that goes on for long."""
        path, _, query = address.partition("?")
        headers = [(b"host", b"demo"), (b"content-type", b"application/json")]
        if session:
            headers.append((b"cookie", f"session={session}".encode()))
        scope = {
            "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": method, "scheme": "https",
            "path": path, "raw_path": path.encode(), "query_string": query.encode(), "root_path": "",
            "headers": headers, "server": ("demo", 443), "client": None,
        }  # fmt: skip
        sent, status, pieces, cookie = False, 500, [], None
        gone = self.open[number] = asyncio.Event()

        async def receive():
            nonlocal sent
            if not sent:
                sent = True
                return {"type": "http.request", "body": body.encode(), "more_body": False}
            await gone.wait()
            return {"type": "http.disconnect"}

        async def send(message):
            nonlocal status, cookie
            if message["type"] == "http.response.start":
                status = message["status"]
                for name, value in message["headers"]:
                    if name == b"set-cookie":
                        cookie = value.decode().split(";")[0].partition("=")[2].strip('"')
            elif text := message.get("body", b"").decode():
                tell(text) if tell else pieces.append(text)

        try:
            await app(scope, receive, send)
        finally:
            self.open.pop(number, None)
        return json.dumps({"status": status, "text": "".join(pieces), "cookie": cookie})

    def leave(self, number: int) -> None:
        if number in self.open:
            self.open[number].set()

    async def examples(self) -> None:
        """Bookings made through the API, like everyone else's, so the calendar isn't empty."""
        sessions, rooms, today = {}, {}, {}
        for path, rows in (("/bookings", EXAMPLES), ("/waitlist", [WAITING])):
            for who, room, days, at, minutes, title in rows:
                if who not in sessions:
                    body = json.dumps({"email": who, "password": seed.PASSWORD})
                    sessions[who] = json.loads(await self.ask("POST", "/api/sign-in", body))["cookie"]
                    found = json.loads(json.loads(await self.ask("GET", "/api/rooms", session=sessions[who]))["text"])
                    rooms |= {r["name"]: r["id"] for r in found}
                    me = json.loads(json.loads(await self.ask("GET", "/api/me", session=sessions[who]))["text"])
                    today[who] = database.run("SELECT (now() AT TIME ZONE %s)::date", [me["timezone"]])[1][0][0]
                booking = {
                    "room_id": rooms[room], "title": title, "start": f"{today[who] + timedelta(days=days)}T{at}",
                    "minutes": minutes, "request_key": str(uuid4()),
                }  # fmt: skip
                await self.ask("POST", f"/api{path}", json.dumps(booking), sessions[who])

    def test(self, folder: str) -> int:
        """The API's own tests, in this engine. Only demo.test.mjs calls this."""
        import pytest

        return int(pytest.main(["-q", "-p", "no:cacheprovider", "--import-mode=prepend", folder]))


demo = Demo()
