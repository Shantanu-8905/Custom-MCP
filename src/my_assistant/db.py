import json
import time

import aiosqlite

DB_PATH = "assistant.db"
CACHE_SECONDS = 60 * 60


async def create_tables() -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS search_cache (
                query TEXT PRIMARY KEY,
                results TEXT NOT NULL,
                created_at REAL NOT NULL
            )
            """
        )
        await db.commit()


async def get_cached_search(query: str) -> list[dict] | None:
    oldest_allowed = time.time() - CACHE_SECONDS
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "SELECT results FROM search_cache WHERE query = ? AND created_at > ?",
            (query, oldest_allowed),
        )
        row = await cursor.fetchone()
    return json.loads(row[0]) if row else None


async def save_search(query: str, results: list[dict]) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR REPLACE INTO search_cache (query, results, created_at) VALUES (?, ?, ?)",
            (query, json.dumps(results), time.time()),
        )
        await db.commit()