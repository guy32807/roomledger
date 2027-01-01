"""Takes the place of psycopg, and talks to PostgreSQL itself, built for the browser, in PostgreSQL's own protocol.

There's one PostgreSQL session, and everybody uses it in turn. That works because nothing here ever waits halfway
through a transaction. Each connection takes on its user's rights before it does anything."""

import asyncio
import json
import struct
from collections import namedtuple
from contextlib import contextmanager
from datetime import UTC, date, datetime, time, timedelta
from types import SimpleNamespace
from uuid import UUID

import demo_host
from pyodide.ffi import to_js

Range = namedtuple("Range", "lower upper bounds")


class Error(Exception):
    pass


class OperationalError(Error):
    pass


class IntegrityError(Error):
    pass


class ExclusionViolation(IntegrityError):
    pass


class InsufficientPrivilege(Error):
    pass


def error(code: str, message: str) -> Error:
    kind = {"23P01": ExclusionViolation, "42501": InsufficientPrivilege}.get(code)
    return (kind or (IntegrityError if code.startswith("23") else Error))(message)


class Jsonb:
    def __init__(self, value):
        self.value = value


# --- values, both ways. The numbers are PostgreSQL's names for its types.

BOOL, BYTES, INT8, INT4, FLOAT, UUIDS, DATE, TIMESTAMP, MOMENT, LENGTH, JSON, PERIOD = (
    16, 17, 20, 23, 701, 2950, 1082, 1114, 1184, 1186, 3802, 3910,
)  # fmt: skip


def outgoing(value) -> tuple[int, bytes | None]:
    """A value with its type. Text has none, so PostgreSQL decides what it is, exactly as with psycopg."""
    match value:
        case None:
            return 0, None
        case bool():
            return BOOL, b"t" if value else b"f"
        case int():
            return (INT4 if abs(value) < 2**31 else INT8), str(value).encode()
        case float():
            return FLOAT, repr(value).encode()
        case bytes():
            return BYTES, b"\\x" + value.hex().encode()
        case UUID():
            return UUIDS, str(value).encode()
        case datetime():
            return (MOMENT if value.tzinfo else TIMESTAMP), value.isoformat(" ").encode()
        case date():
            return DATE, value.isoformat().encode()
        case timedelta():
            return LENGTH, f"{value.total_seconds()} seconds".encode()
        case Jsonb():
            return JSON, json.dumps(value.value).encode()
        case Range():
            return PERIOD, f"{value.bounds[0]}{value.lower},{value.upper}{value.bounds[1]}".encode()
    return 0, str(value).encode()


def moment(text: str) -> datetime:
    return datetime.fromisoformat(text).astimezone(UTC)


def period(text: str) -> Range:
    lower, upper = (moment(t.strip('"')) for t in text[1:-1].split(","))
    return Range(lower, upper, text[0] + text[-1])


INCOMING = {
    BOOL: lambda t: t == "t", BYTES: lambda t: bytes.fromhex(t[2:]), INT8: int, INT4: int, 21: int, FLOAT: float,
    700: float, UUIDS: UUID, DATE: date.fromisoformat, TIMESTAMP: datetime.fromisoformat, MOMENT: moment,
    1083: time.fromisoformat, JSON: json.loads, 114: json.loads, PERIOD: period,
}  # fmt: skip


def numbered(sql: str, values) -> tuple[str, list]:
    """psycopg writes %s or %(name)s, and PostgreSQL itself $1."""
    if not values:
        return sql, []
    if isinstance(values, dict):
        names = [n for n in values if f"%({n})s" in sql]
        for i, name in enumerate(names, 1):
            sql = sql.replace(f"%({name})s", f"${i}")
        return sql, [values[n] for n in names]
    first, *rest = sql.split("%s")
    return first + "".join(f"${i}{part}" for i, part in enumerate(rest, 1)), list(values)


# --- the protocol


def message(kind: bytes, body: bytes) -> bytes:
    return kind + struct.pack("!i", len(body) + 4) + body


def talk(sent: bytes):
    """Sends bytes, and gives each message that comes back."""
    answer, at = demo_host.talk(to_js(sent)).to_bytes(), 0
    while at < len(answer):
        size = struct.unpack_from("!i", answer, at + 1)[0]
        yield answer[at : at + 1], answer[at + 5 : at + 1 + size]
        at += 1 + size


def text_at(body: bytes, at: int) -> tuple[str, int]:
    end = body.index(0, at)
    return body[at:end].decode(), end + 1


listeners: set["Listener"] = set()


def run(sql: str, values=None) -> tuple[list[tuple[str, int]], list[tuple], int]:
    """One statement. Without values there may be several, as in a migration."""
    sql, used = numbered(sql, values)
    if used:
        given = [outgoing(v) for v in used]
        bind = b"".join(struct.pack("!i", -1 if v is None else len(v)) + (v or b"") for _, v in given)
        types = struct.pack(f"!h{len(given)}i", len(given), *(t for t, _ in given))
        sent = (
            message(b"P", b"\0" + sql.encode() + b"\0" + types)
            + message(b"B", b"\0\0" + struct.pack("!hh", 0, len(given)) + bind + struct.pack("!h", 0))
            + message(b"D", b"P\0")
            + message(b"E", b"\0" + struct.pack("!i", 0))
            + message(b"S", b"")
        )
    else:
        sent = message(b"Q", sql.encode() + b"\0")
    fields, rows, count, failed = [], [], 0, None
    for kind, body in talk(sent):
        if kind == b"T":
            fields, rows, at = [], [], 2
            for _ in range(struct.unpack_from("!h", body)[0]):
                name, at = text_at(body, at)
                fields.append((name, struct.unpack_from("!i", body, at + 6)[0]))
                at += 18
        elif kind == b"D":
            row, at = [], 2
            for _, type_ in fields:
                size = struct.unpack_from("!i", body, at)[0]
                at += 4
                row.append(None if size < 0 else INCOMING.get(type_, str)(body[at : at + size].decode()))
                at += max(size, 0)
            rows.append(tuple(row))
        elif kind == b"C":
            last = text_at(body, 0)[0].split()[-1]
            count = int(last) if last.isdigit() else 0
        elif kind == b"E":
            parts = {p[:1]: p[1:].decode() for p in body.split(b"\0") if p}
            failed = failed or error(parts[b"C"], parts[b"M"])
        elif kind == b"A":
            channel, at = text_at(body, 4)
            payload = text_at(body, at)[0]
            for listener in list(listeners):
                listener.hear(channel, payload)
    if failed:
        raise failed
    return fields, rows, count


class Found:
    def __init__(self, answer, as_dict: bool):
        fields, rows, self.rowcount = answer
        names = [name for name, _ in fields]
        self.rows = [dict(zip(names, row, strict=True)) for row in rows] if as_dict else rows

    def fetchall(self):
        rows, self.rows = self.rows, []
        return rows

    def fetchone(self):
        return self.rows.pop(0) if self.rows else None

    def __iter__(self):
        return iter(self.fetchall())


class Connection:
    def __class_getitem__(cls, _):
        return cls

    info = SimpleNamespace(backend_pid=1)

    def __init__(self, url: str, autocommit: bool = False, row_factory=None, **_):
        self.user, self.autocommit, self.as_dict = url.split("//")[1].split("@")[0], autocommit, bool(row_factory)
        self.inside, self.depth = False, 0

    def become(self, local: str) -> None:
        run(f"SET {local} ROLE {'roomledger_app' if self.user == 'roomledger_app' else 'postgres'}")

    def execute(self, sql: str, values=None) -> Found:
        if self.autocommit and not self.inside:
            self.become("SESSION")
        else:
            self.begin()
        return Found(run(sql, values), self.as_dict)

    def begin(self) -> None:
        if not self.inside:
            run("BEGIN")
            self.inside = True
            self.become("LOCAL")

    def end(self, how: str) -> None:
        if self.inside:
            self.inside = False
            run(how)

    @contextmanager
    def transaction(self):
        """Inside another transaction this is a savepoint."""
        outermost = not self.inside
        self.begin()
        self.depth += 1
        name = f"inner_{self.depth}"
        if not outermost:
            run(f"SAVEPOINT {name}")
        try:
            yield self
        except BaseException:
            self.end("ROLLBACK") if outermost else run(f"ROLLBACK TO {name}; RELEASE {name}")
            raise
        else:
            self.end("COMMIT") if outermost else run(f"RELEASE {name}")
        finally:
            self.depth -= 1

    def __enter__(self):
        return self

    def __exit__(self, kind, *_):
        self.end("ROLLBACK" if kind else "COMMIT")


class ConnectionPool:
    def __init__(self, url: str, kwargs: dict, **_):
        self.one = Connection(url, **kwargs)

    def open(self) -> None:
        pass

    def close(self) -> None:
        pass

    @contextmanager
    def connection(self):
        with self.one as conn:
            yield conn


class Listener:
    """Psycopg's asynchronous connection, as far as it's used to listen."""

    def __init__(self):
        self.channels, self.heard = set(), asyncio.Queue()

    @classmethod
    async def connect(cls, *_, **__):
        return cls()

    def hear(self, channel: str, payload: str) -> None:
        if channel in self.channels:
            self.heard.put_nowait(SimpleNamespace(channel=channel, payload=payload))

    async def execute(self, sql: str) -> None:
        run(sql)
        self.channels.add(sql.split()[1])

    async def notifies(self):
        while True:
            yield await self.heard.get()

    async def __aenter__(self):
        listeners.add(self)
        return self

    async def __aexit__(self, *_):
        listeners.discard(self)
