from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from my_assistant import db, maps
from my_assistant.server import days_until


def test_days_until_tomorrow():
    tomorrow = datetime.now(ZoneInfo("Asia/Kolkata")).date() + timedelta(days=1)
    assert days_until(tomorrow.isoformat()) == 1


def test_days_until_explains_wrong_format():
    with pytest.raises(ToolError, match="YYYY-MM-DD"):
        days_until("26 January")


async def test_cache_returns_saved_results():
    await db.save_search("pune", [{"title": "Pune"}])
    assert await db.get_cached_search("pune") == [{"title": "Pune"}]


async def test_cache_ignores_old_results(monkeypatch):
    await db.save_search("pune", [{"title": "Pune"}])
    monkeypatch.setattr(db, "CACHE_SECONDS", -1)
    assert await db.get_cached_search("pune") is None


async def test_same_place_is_requested_once(monkeypatch):
    calls = []

    async def fake_get_json(url, params):
        calls.append(params["q"])
        return [{"display_name": "Baner, Pune", "lat": "18.55", "lon": "73.78"}]

    monkeypatch.setattr(maps, "get_json", fake_get_json)
    await maps.search_places("Baner, Pune")
    await maps.search_places(" baner, PUNE ")
    assert calls == ["Baner, Pune"]