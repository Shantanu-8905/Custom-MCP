import os

os.environ["TAVILY_API_KEY"] = "test-key"

import json

import httpx
import pytest

from my_assistant import api, db, login
from my_assistant.config import settings


@pytest.fixture(autouse=True)
async def test_database(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    await db.create_tables()


@pytest.fixture(autouse=True)
def signed_in(request, monkeypatch):
    login.wrong_tries.clear()
    if "real_login" not in request.keywords:
        monkeypatch.setitem(api.app.dependency_overrides, api.only_signed_in, lambda: None)


@pytest.fixture
def google(monkeypatch):
    state = {"left": 250, "answer": {}, "status": 200, "searches": [], "key": "very-secret-key"}
    real_client = httpx.AsyncClient

    def handle(request):
        if request.url.host == "api.tavily.com":
            page = {"title": "Tee page", "url": "https://www.myntra.com/tee", "content": "Rs 999"}
            state["tavily"] = json.loads(request.content)
            state["sites"] = state["tavily"].get("include_domains")
            return httpx.Response(200, json={"results": [page]})
        assert request.url.params["api_key"] == state["key"]
        if request.url.path == "/account.json":
            return httpx.Response(200, json={"plan_searches_left": state["left"]})
        state["searches"].append(dict(request.url.params))
        return httpx.Response(state["status"], json=state["answer"])

    class FakeClient(real_client):
        def __init__(self, **options):
            super().__init__(**{"transport": httpx.MockTransport(handle), **options})

    monkeypatch.setattr(settings, "serpapi_api_key", state["key"])
    monkeypatch.setattr(httpx, "AsyncClient", FakeClient)
    return state
