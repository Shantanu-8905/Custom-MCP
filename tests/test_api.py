import json

import httpx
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


def groq_reply(message):
    choice = {"index": 0, "finish_reason": "stop", "message": {"role": "assistant", **message}}
    body = {"id": "1", "object": "chat.completion", "created": 1, "model": "test", "choices": [choice]}
    return httpx.Response(200, json=body)


async def ask(text):
    transport = httpx.ASGITransport(app=api.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        return await client.post("/chat", json={"messages": [{"role": "user", "text": text}]})


async def test_chat_runs_the_tool_groq_asks_for(monkeypatch):
    call = {
        "id": "call_1",
        "type": "function",
        "function": {"name": "days_until", "arguments": '{"target_date": "26 January"}'},
    }
    requests = use_fake_groq(monkeypatch, [groq_reply({"tool_calls": [call]}), groq_reply({"content": "Done"})])
    response = await ask("How many days?")
    assert response.json() == {"reply": "Done", "tools_used": ["days_until"]}
    assert "YYYY-MM-DD" in requests[1]["messages"][-1]["content"]


async def test_wrong_key_gives_a_clear_error(monkeypatch):
    use_fake_groq(monkeypatch, [httpx.Response(401, json={"error": {"message": "Invalid API Key"}})])
    response = await ask("Hello")
    assert response.status_code == 502
    assert "Invalid API Key" in response.json()["detail"]


async def test_usage_limit_gives_a_clear_error(monkeypatch):
    use_fake_groq(monkeypatch, [httpx.Response(429, json={"error": {"message": "Rate limit"}})])
    response = await ask("Hello")
    assert "usage limit" in response.json()["detail"]
