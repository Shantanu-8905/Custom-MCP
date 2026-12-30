import json
import time
import uuid

import aiosqlite

from my_assistant import db


async def save_turn(
    conversation_id: str | None, question: str, reply: str, tools_used: list[str], cards: list[dict]
) -> str:
    now = time.time()
    async with aiosqlite.connect(db.DB_PATH) as connection:
        if conversation_id is None:
            conversation_id = str(uuid.uuid4())
            await connection.execute(
                "INSERT INTO conversations (id, title, updated_at) VALUES (?, ?, ?)",
                (conversation_id, question[:50], now),
            )
        else:
            await connection.execute("UPDATE conversations SET updated_at = ? WHERE id = ?", (now, conversation_id))

        for role, text, tools in (("user", question, []), ("assistant", reply, tools_used)):
            cursor = await connection.execute(
                "INSERT INTO messages (conversation_id, role, text, tools, created_at) VALUES (?, ?, ?, ?, ?)",
                (conversation_id, role, text, json.dumps(tools), now),
            )
        if cards:
            await connection.execute(
                "INSERT INTO cards (message_id, items) VALUES (?, ?)", (cursor.lastrowid, json.dumps(cards))
            )
        await connection.commit()
    return conversation_id


async def list_conversations() -> list[dict]:
    async with aiosqlite.connect(db.DB_PATH) as connection:
        cursor = await connection.execute(
            "SELECT id, title, conversation_id IS NOT NULL AS pinned FROM conversations "
            "LEFT JOIN pins ON conversation_id = id ORDER BY pinned DESC, updated_at DESC LIMIT 50"
        )
        rows = await cursor.fetchall()
    return [{"id": row[0], "title": row[1], "pinned": bool(row[2])} for row in rows]


async def get_messages(conversation_id: str) -> list[dict]:
    async with aiosqlite.connect(db.DB_PATH) as connection:
        cursor = await connection.execute(
            "SELECT role, text, tools, items FROM messages LEFT JOIN cards ON message_id = id "
            "WHERE conversation_id = ? ORDER BY id",
            (conversation_id,),
        )
        rows = await cursor.fetchall()
    return [{"role": row[0], "text": row[1], "tools": json.loads(row[2]), "cards": json.loads(row[3] or "[]")} for row in rows]


async def change_conversation(conversation_id: str, title: str | None, pinned: bool | None) -> bool:
    async with aiosqlite.connect(db.DB_PATH) as connection:
        cursor = await connection.execute("SELECT 1 FROM conversations WHERE id = ?", (conversation_id,))
        if await cursor.fetchone() is None:
            return False
        if title is not None:
            await connection.execute("UPDATE conversations SET title = ? WHERE id = ?", (title, conversation_id))
        if pinned is True:
            await connection.execute("INSERT OR IGNORE INTO pins (conversation_id) VALUES (?)", (conversation_id,))
        if pinned is False:
            await connection.execute("DELETE FROM pins WHERE conversation_id = ?", (conversation_id,))
        await connection.commit()
    return True


async def delete_conversation(conversation_id: str) -> None:
    async with aiosqlite.connect(db.DB_PATH) as connection:
        await connection.execute(
            "DELETE FROM cards WHERE message_id IN (SELECT id FROM messages WHERE conversation_id = ?)",
            (conversation_id,),
        )
        await connection.execute("DELETE FROM pins WHERE conversation_id = ?", (conversation_id,))
        await connection.execute("DELETE FROM messages WHERE conversation_id = ?", (conversation_id,))
        await connection.execute("DELETE FROM conversations WHERE id = ?", (conversation_id,))
        await connection.commit()
