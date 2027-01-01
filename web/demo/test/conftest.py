"""Runs the API's own tests inside the demo's engine: the same rules, in the PostgreSQL of a page. Only the way in is
different, because a page has no threads, no network and one database."""

import concurrent.futures
import json
from types import SimpleNamespace

import pytest
import start

from app import seed


class InTurn:
    """A thread pool for a place without threads. PostgreSQL still has to refuse 19 of 20 people."""

    def __init__(self, *_):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    map = staticmethod(map)


concurrent.futures.ThreadPoolExecutor = InTurn


class Client:
    def __init__(self):
        self.cookies = {}

    def _send(self, method, path, body="", headers=None):
        session = (headers or {}).get("Cookie", "").removeprefix("session=") or self.cookies.get("session", "")
        work = start.demo.ask(method, path, body, session)
        try:
            work.send(None)  # nothing in an ordinary request waits, so one step finishes it
        except StopIteration as done:
            answer = json.loads(done.value)
        else:
            raise AssertionError("the request waited for something")
        if answer["cookie"]:
            self.cookies["session"] = answer["cookie"]
        return SimpleNamespace(status_code=answer["status"], json=lambda: json.loads(answer["text"]))

    def get(self, path, headers=None):
        return self._send("GET", path, headers=headers)

    def post(self, path, json=None):
        return self._send("POST", path, "" if json is None else globals()["json"].dumps(json))


@pytest.fixture(scope="session")
def owner_url():
    return start.OWNER


@pytest.fixture(scope="session")
def server():
    return Client()


@pytest.fixture
def sign_in():
    def go(email):
        client = Client()
        assert client.post("/api/sign-in", json={"email": email, "password": seed.PASSWORD}).status_code == 200
        return client

    return go


@pytest.fixture
def ben(sign_in):
    return sign_in("ben@maple.test")


@pytest.fixture
def cy(sign_in):
    return sign_in("cy@maple.test")


@pytest.fixture
def dina(sign_in):
    return sign_in("dina@harbor.test")
