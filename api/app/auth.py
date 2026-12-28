import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import Cookie, Depends, HTTPException

from . import db

SESSION = timedelta(days=7)


def hash_password(password: str) -> str:
    """scrypt is slow on purpose. The salt makes two equal passwords look different."""
    salt = secrets.token_bytes(16)
    return f"{salt.hex()}:{_scrypt(password, salt).hex()}"


def check_password(password: str, stored: str) -> bool:
    salt, expected = (bytes.fromhex(x) for x in stored.split(":"))
    return hmac.compare_digest(_scrypt(password, salt), expected)


def _scrypt(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**15, r=8, p=1, maxmem=64 * 1024 * 1024)


NOBODY = hash_password("no one has this password")


def _fingerprint(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()


def sign_in(email: str, password: str) -> str | None:
    """Returns a token for the cookie, or nothing. It never says which of the two was wrong."""
    with db.pool.connection() as conn:
        user = conn.execute("SELECT id, password_hash FROM users WHERE email = %s", [email]).fetchone()
        # Check a password even when there's no such user. A faster answer would reveal who has an account.
        ok = check_password(password, user["password_hash"] if user else NOBODY)
        if not user or not ok:
            return None
        token = secrets.token_urlsafe(32)
        conn.execute("DELETE FROM sessions WHERE expires_at < now()")
        conn.execute(
            "INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (%s, %s, %s)",
            [_fingerprint(token), user["id"], datetime.now(UTC) + SESSION],
        )
        return token


def sign_out(token: str) -> None:
    with db.pool.connection() as conn:
        conn.execute("DELETE FROM sessions WHERE token_hash = %s", [_fingerprint(token)])


def current_user(session: Annotated[str | None, Cookie()] = None) -> dict:
    if session:
        with db.pool.connection() as conn:
            user = conn.execute(
                """
                SELECT u.id, u.org_id, u.name, u.role, o.name AS org, o.timezone
                FROM sessions s JOIN users u ON u.id = s.user_id JOIN orgs o ON o.id = u.org_id
                WHERE s.token_hash = %s AND s.expires_at > now()
                """,
                [_fingerprint(session)],
            ).fetchone()
        if user:
            return user
    raise HTTPException(401, "Please sign in.")


User = Annotated[dict, Depends(current_user)]


def current_manager(user: User) -> dict:
    if user["role"] != "manager":
        raise HTTPException(403, "Only managers can see this.")
    return user


Manager = Annotated[dict, Depends(current_manager)]
