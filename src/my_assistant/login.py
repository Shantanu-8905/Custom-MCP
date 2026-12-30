import asyncio
import hashlib
import hmac
import secrets
import sqlite3
import time
from collections import deque

import aiosqlite

from my_assistant import db

SESSION_SECONDS = 7 * 24 * 60 * 60
MAX_WRONG_TRIES = 5
WAIT_SECONDS = 15 * 60

wrong_tries: deque[float] = deque(maxlen=MAX_WRONG_TRIES)
one_at_a_time = asyncio.Lock()


class SignInProblem(Exception):
    pass


class TooManyTries(SignInProblem):
    pass


def hash_password(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**15, r=8, p=3, maxmem=2**26)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


async def get_owner() -> tuple[str, bytes, bytes] | None:
    async with aiosqlite.connect(db.DB_PATH) as connection:
        cursor = await connection.execute("SELECT username, salt, password_hash FROM owner")
        return await cursor.fetchone()


async def create_owner(username: str, password: str) -> None:
    salt = secrets.token_bytes(16)
    password_hash = await asyncio.to_thread(hash_password, password, salt)
    async with aiosqlite.connect(db.DB_PATH) as connection:
        try:
            await connection.execute(
                "INSERT INTO owner (id, username, salt, password_hash) VALUES (1, ?, ?, ?)",
                (username, salt, password_hash),
            )
        except sqlite3.IntegrityError as error:
            raise SignInProblem("A login already exists. Sign in instead.") from error
        await connection.commit()


async def check_password(username: str, password: str) -> None:
    async with one_at_a_time:
        if len(wrong_tries) == MAX_WRONG_TRIES and time.monotonic() - wrong_tries[0] < WAIT_SECONDS:
            raise TooManyTries("Too many wrong tries. Wait 15 minutes, then try again.")
        owner = await get_owner()
        saved_name, salt, saved_hash = owner or ("", bytes(16), b"")
        password_hash = await asyncio.to_thread(hash_password, password, salt)
        same_name = hmac.compare_digest(username.casefold().encode(), saved_name.casefold().encode())
        same_password = hmac.compare_digest(password_hash, saved_hash)
        if not (owner and same_name and same_password):
            wrong_tries.append(time.monotonic())
            raise SignInProblem("Invalid username or password. Please check both and try again.")
        wrong_tries.clear()


async def start_session() -> str:
    token = secrets.token_urlsafe(32)
    now = time.time()
    async with aiosqlite.connect(db.DB_PATH) as connection:
        await connection.execute("DELETE FROM sessions WHERE expires_at < ?", (now,))
        await connection.execute(
            "INSERT INTO sessions (token_hash, expires_at) VALUES (?, ?)", (hash_token(token), now + SESSION_SECONDS)
        )
        await connection.commit()
    return token


async def is_signed_in(token: str | None) -> bool:
    if not token:
        return False
    async with aiosqlite.connect(db.DB_PATH) as connection:
        cursor = await connection.execute(
            "SELECT 1 FROM sessions WHERE token_hash = ? AND expires_at > ?", (hash_token(token), time.time())
        )
        return await cursor.fetchone() is not None


async def end_session(token: str | None) -> None:
    async with aiosqlite.connect(db.DB_PATH) as connection:
        await connection.execute("DELETE FROM sessions WHERE token_hash = ?", (hash_token(token or ""),))
        await connection.commit()


async def remove_owner() -> None:
    async with aiosqlite.connect(db.DB_PATH) as connection:
        await connection.execute("DELETE FROM sessions")
        await connection.execute("DELETE FROM owner")
        await connection.commit()
