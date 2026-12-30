import json
from datetime import UTC, date, datetime, timedelta
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from google.auth.exceptions import RefreshError
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from mcp.server.mcpserver.exceptions import ToolError

from my_assistant import api, google_auth, google_data


@pytest.fixture
def client():
    transport = httpx.ASGITransport(app=api.app)
    return httpx.AsyncClient(transport=transport, base_url="http://localhost")


@pytest.fixture
def google_app(tmp_path):
    details = {
        "client_id": "id",
        "client_secret": "secret",
        "auth_uri": "https://accounts.google.com/o/oauth2/auth",
        "token_uri": "https://oauth2.googleapis.com/token",
        "redirect_uris": ["http://localhost"],
    }
    (tmp_path / "credentials.json").write_text(json.dumps({"installed": details}))


def save_token(service, hours=1):
    expiry = (datetime.now(UTC) + timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")
    token = {"token": "abc", "refresh_token": "r", "client_id": "id", "client_secret": "s", "expiry": expiry}
    google_auth.token_path(service).write_text(json.dumps(token))


def fake_google(monkeypatch, handle):
    real_client = httpx.AsyncClient
    transport = httpx.MockTransport(handle)
    monkeypatch.setattr(google_data.httpx, "AsyncClient", lambda **options: real_client(transport=transport, **options))


async def test_connect_and_disconnect(client, google_app, monkeypatch):
    def fake_fetch(flow, code):
        assert code == "good"
        flow.oauth2session.token = {"access_token": "a", "refresh_token": "r", "expires_at": 9999999999}

    monkeypatch.setattr(Flow, "fetch_token", fake_fetch)
    monkeypatch.setattr(google_auth.httpx, "post", lambda *args, **options: None)
    url = (await client.post("/connections/calendar")).json()["url"]
    sent = parse_qs(urlsplit(url).query)
    assert sent["scope"] == ["https://www.googleapis.com/auth/calendar.readonly"]
    assert sent["redirect_uri"] == ["http://localhost:8000/google/callback"]
    assert sent["code_challenge_method"] == ["S256"]

    callback = {"state": sent["state"][0], "code": "good"}
    first = await client.get("/google/callback", params=callback)
    assert first.headers["location"] == "http://localhost:3000/?connected=calendar"
    assert (await client.get("/connections")).json()["connected"] == {"calendar": True, "gmail": False}

    again = await client.get("/google/callback", params=callback)
    assert "expired" in again.headers["location"]
    await client.delete("/connections/calendar")
    assert (await client.get("/connections")).json()["connected"]["calendar"] is False


async def test_unknown_sign_in_is_refused(client):
    response = await client.get("/google/callback", params={"state": "made-up", "code": "x"})
    assert "problem=" in response.headers["location"]


async def test_connect_needs_the_google_file(client):
    response = await client.post("/connections/gmail")
    assert response.status_code == 400
    assert "credentials.json" in response.json()["detail"]


async def test_tools_explain_when_not_connected():
    with pytest.raises(ToolError, match="Connections"):
        await google_data.list_events(date(2027, 1, 1), 1)


async def test_expired_sign_in_is_removed(monkeypatch):
    def refuse(self, request):
        raise RefreshError("invalid_grant")

    monkeypatch.setattr(Credentials, "refresh", refuse)
    save_token("gmail", hours=-1)
    with pytest.raises(ToolError, match="expired"):
        await google_data.find_emails("is:unread", 5)
    assert not google_auth.is_connected("gmail")


async def test_calendar_events(monkeypatch):
    def handle(request):
        assert request.headers["authorization"] == "Bearer abc"
        assert request.url.params["timeMin"] == "2027-01-01T00:00:00+05:30"
        event = {"summary": "Call", "start": {"dateTime": "10:00"}, "end": {"dateTime": "11:00"}}
        return httpx.Response(200, json={"items": [event, {"start": {"date": "d"}, "end": {"date": "e"}}]})

    save_token("calendar")
    fake_google(monkeypatch, handle)
    events = await google_data.list_events(date(2027, 1, 1), 1)
    assert [event["title"] for event in events] == ["Call", "(No title)"]


async def test_emails(monkeypatch):
    def handle(request):
        if request.url.path.endswith("/messages"):
            return httpx.Response(200, json={"messages": [{"id": "1"}]})
        assert request.url.params.get_list("metadataHeaders") == ["From", "Subject", "Date"]
        headers = [{"name": "From", "value": "Asha"}, {"name": "Subject", "value": "Hi"}]
        return httpx.Response(200, json={"snippet": "Hello", "labelIds": ["UNREAD"], "payload": {"headers": headers}})

    save_token("gmail")
    fake_google(monkeypatch, handle)
    email = (await google_data.find_emails("is:unread", 5))[0]
    assert (email["from"], email["preview"], email["unread"]) == ("Asha", "Hello", True)


async def test_disabled_api_is_explained(monkeypatch):
    save_token("gmail")
    fake_google(monkeypatch, lambda request: httpx.Response(403, json={"error": {"details": "SERVICE_DISABLED"}}))
    with pytest.raises(ToolError, match="enable it in Google Cloud"):
        await google_data.find_emails("x", 1)
