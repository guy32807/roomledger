import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import Cookie, FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from . import auth, bookings, db, live, reports
from .auth import Manager, User
from .config import settings


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    db.pool.open()
    listener = asyncio.create_task(live.listen())
    yield
    listener.cancel()
    db.pool.close()


app = FastAPI(title="RoomLedger API", lifespan=lifespan)


@app.exception_handler(bookings.Problem)
def problem(_: Request, e: bookings.Problem) -> JSONResponse:
    return JSONResponse({"detail": str(e)}, status_code=e.status)


@app.get("/api/health")
def health() -> dict[str, str]:
    with db.pool.connection() as conn:
        conn.execute("SELECT 1")
    return {"status": "ok"}


class SignIn(BaseModel):
    email: str = Field(max_length=200)
    password: str = Field(max_length=200)


@app.post("/api/sign-in")
def sign_in(body: SignIn, response: Response) -> dict[str, bool]:
    token = auth.sign_in(body.email, body.password)
    if token is None:
        raise HTTPException(401, "That email and password don't match.")
    # httponly hides the cookie from scripts. "lax" stops other sites from sending it with their own forms.
    response.set_cookie(
        "session",
        token,
        max_age=int(auth.SESSION.total_seconds()),
        httponly=True,
        samesite="lax",
        secure=settings.secure_cookies,
    )
    return {"ok": True}


@app.post("/api/sign-out")
def sign_out(response: Response, session: Annotated[str | None, Cookie()] = None) -> dict[str, bool]:
    if session:
        auth.sign_out(session)
    response.delete_cookie("session")
    return {"ok": True}


@app.get("/api/me")
def me(user: User) -> dict:
    return {k: user[k] for k in ("name", "role", "org", "timezone")}


@app.get("/api/rooms")
def rooms(user: User) -> list[dict]:
    with db.as_user(user["org_id"], user["id"]) as conn:
        return conn.execute("SELECT id, name, seats FROM rooms ORDER BY seats, name").fetchall()


@app.get("/api/day/{on}")
def day(on: date, user: User) -> dict:
    with db.as_user(user["org_id"], user["id"]) as conn:
        return bookings.day(conn, user, on)


@app.post("/api/bookings", status_code=201)
def create_booking(body: bookings.BookingIn, user: User) -> dict:
    with db.as_user(user["org_id"], user["id"]) as conn:
        return bookings.create(conn, user, body)


@app.post("/api/bookings/{booking_id}/cancel")
def cancel_booking(booking_id: UUID, user: User) -> dict[str, bool]:
    with db.as_user(user["org_id"], user["id"]) as conn:
        bookings.cancel(conn, user, booking_id)
    return {"ok": True}


@app.post("/api/waitlist", status_code=201)
def join_waitlist(body: bookings.BookingIn, user: User) -> dict[str, bool]:
    with db.as_user(user["org_id"], user["id"]) as conn:
        bookings.join_waitlist(conn, user, body)
    return {"ok": True}


@app.get("/api/emails")
def emails(user: User) -> list[dict]:
    with db.as_user(user["org_id"], user["id"]) as conn:
        return conn.execute(
            "SELECT id, subject, to_char(sent_at AT TIME ZONE %s, 'Mon FMDD, HH24:MI') AS sent_at "
            "FROM emails WHERE user_id = %s ORDER BY id DESC LIMIT 50",
            [user["timezone"], user["id"]],
        ).fetchall()


@app.get("/api/live")
async def live_updates(user: User) -> StreamingResponse:
    return StreamingResponse(
        live.stream(str(user["org_id"])),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache, no-transform"},
    )


@app.get("/api/search")
def search(q: Annotated[str, Query(min_length=1, max_length=100)], user: User) -> list[dict]:
    with db.as_user(user["org_id"], user["id"]) as conn:
        return reports.search(conn, user["timezone"], q)


@app.get("/api/usage")
def usage(first: date, last: date, user: Manager) -> list[dict]:
    if not 0 <= (last - first).days <= 366:
        raise HTTPException(422, "Choose a period of up to a year.")
    with db.as_user(user["org_id"], user["id"]) as conn:
        return reports.usage(conn, user["timezone"], first, last)


@app.get("/api/history")
def history(user: Manager) -> list[dict]:
    with db.as_user(user["org_id"], user["id"]) as conn:
        return reports.history(conn, user["timezone"])
