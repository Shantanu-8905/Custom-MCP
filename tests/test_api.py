import json

import httpx
import pytest
from groq import AsyncGroq

from my_assistant import api


def use_fake_groq(monkeypatch, replies):
    requests = []

    def handle(request):
        requests.append(json.loads(request.content))
        return replies.pop(0)

    fake_http = httpx.AsyncClient(transport=httpx.MockTransport(handle))
    monkeypatch.setattr(api, "groq", AsyncGroq(api_key="test", http_client=fake_http, max_retries=0))
    return requests


def groq_reply(*deltas):
    lines = []
    for delta in deltas:
        choice = {"index": 0, "finish_reason": None, "delta": delta}
        chunk = {"id": "1", "object": "chat.completion.chunk", "created": 1, "model": "test", "choices": [choice]}
        lines.append(f"data: {json.dumps(chunk)}\n\n")
    return httpx.Response(200, headers={"content-type": "text/event-stream"}, text="".join(lines) + "data: [DONE]\n\n")


def make_client():
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=api.app), base_url="http://localhost")


async def ask(text, conversation_id=None):
    async with make_client() as client:
        return await client.post("/chat", json={"message": text, "conversation_id": conversation_id})


def events(response):
    return [json.loads(line) for line in response.text.splitlines()]


async def test_chat_streams_each_step(monkeypatch):
    start = {"index": 0, "id": "call_1", "type": "function", "function": {"name": "days_until", "arguments": '{"target_'}}
    rest = {"index": 0, "function": {"arguments": 'date": "26 January"}'}}
    requests = use_fake_groq(
        monkeypatch,
        [
            groq_reply({"reasoning": "Need a tool"}, {"tool_calls": [start]}, {"tool_calls": [rest]}),
            groq_reply({"content": "Al"}, {"content": "l done"}),
        ],
    )
    steps = events(await ask("How many days?"))
    assert [step["type"] for step in steps] == ["thinking", "tool", "tool_done", "text", "text", "done"]
    assert steps[1]["arguments"] == {"target_date": "26 January"}
    assert steps[2]["ok"] is False
    assert steps[-1]["reply"] == "All done"
    assert steps[-1]["tools_used"] == ["days_until"]
    assert "YYYY-MM-DD" in requests[1]["messages"][-1]["content"]


async def test_wrong_key_gives_a_clear_error(monkeypatch):
    use_fake_groq(monkeypatch, [httpx.Response(401, json={"error": {"message": "Invalid API Key"}})])
    step = events(await ask("Hello"))[-1]
    assert step["type"] == "error"
    assert "Invalid API Key" in step["detail"]


async def test_usage_limit_gives_a_clear_error(monkeypatch):
    use_fake_groq(monkeypatch, [httpx.Response(429, json={"error": {"message": "Rate limit"}})])
    assert "usage limit" in events(await ask("Hello"))[-1]["detail"]


async def test_chat_is_saved_and_remembered(monkeypatch):
    requests = use_fake_groq(monkeypatch, [groq_reply({"content": "Hi Asha"}), groq_reply({"content": "Asha"})])
    conversation_id = events(await ask("I am Asha"))[-1]["conversation_id"]
    await ask("What is my name?", conversation_id)
    sent = [message["content"] for message in requests[1]["messages"][1:]]
    assert sent == ["I am Asha", "Hi Asha", "What is my name?"]

    async with make_client() as client:
        saved = (await client.get(f"/conversations/{conversation_id}")).json()
        chats = (await client.get("/conversations")).json()
    assert [message["text"] for message in saved] == ["I am Asha", "Hi Asha", "What is my name?", "Asha"]
    assert chats == [{"id": conversation_id, "title": "I am Asha", "pinned": False}]


async def test_deleted_chat_is_gone(monkeypatch):
    use_fake_groq(monkeypatch, [groq_reply({"content": "Hi"})])
    conversation_id = events(await ask("Hello"))[-1]["conversation_id"]
    async with make_client() as client:
        await client.delete(f"/conversations/{conversation_id}")
        assert (await client.get("/conversations")).json() == []
    assert (await ask("Still there?", conversation_id)).status_code == 404


async def test_rename_and_pin(monkeypatch):
    use_fake_groq(monkeypatch, [groq_reply({"content": "Hi"}) for _ in range(3)])
    first = events(await ask("First"))[-1]["conversation_id"]
    await ask("Second")
    async with make_client() as client:

        async def titles():
            return [(chat["title"], chat["pinned"]) for chat in (await client.get("/conversations")).json()]

        address = f"/conversations/{first}"
        assert (await client.patch(address, json={"title": "  Trip plan "})).status_code == 204
        assert await titles() == [("Second", False), ("Trip plan", False)]
        for _ in range(2):
            assert (await client.patch(address, json={"pinned": True})).status_code == 204
        assert await titles() == [("Trip plan", True), ("Second", False)]
        await ask("More", first)
        assert (await titles())[0] == ("Trip plan", True)
        await client.patch(address, json={"pinned": False})
        assert ("Trip plan", False) in await titles()
        assert (await client.patch(address, json={"title": "   "})).status_code == 422
        assert (await client.patch("/conversations/none", json={"pinned": True})).status_code == 404


async def test_failed_message_is_not_saved(monkeypatch):
    use_fake_groq(monkeypatch, [httpx.Response(401, json={"error": {"message": "Invalid API Key"}})])
    await ask("Hello")
    async with make_client() as client:
        assert (await client.get("/conversations")).json() == []


@pytest.mark.parametrize(
    "headers",
    [
        {"host": "evil.example"},
        {"x-forwarded-host": "evil.example:3000"},
        {"origin": "https://evil.example"},
        {"origin": "null"},
        {"host": "localhost.evil.example"},
    ],
)
async def test_other_websites_are_blocked(headers):
    async with make_client() as client:
        assert (await client.get("/conversations", headers=headers)).status_code == 403


async def test_own_page_is_allowed():
    headers = {"x-forwarded-host": "localhost:3000", "origin": "http://localhost:3000"}
    async with make_client() as client:
        assert (await client.get("/conversations", headers=headers)).status_code == 200
