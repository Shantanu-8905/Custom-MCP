import os

os.environ["TAVILY_API_KEY"] = "test-key"

import pytest

from my_assistant import db


@pytest.fixture(autouse=True)
async def test_database(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    await db.create_tables()