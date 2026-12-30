import asyncio

import aiosqlite
import httpx
import pytest

from my_assistant import api, db, login

pytestmark = pytest.mark.real_login
DETAILS = {"username": "Asha", "password": "correct horse battery"}
WRONG = {"username": "Asha", "password": "not the password"}


@pytest.fixture
async def browser():
    transport = httpx.ASGITransport(app=api.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://localhost") as client:
        yield client


def every_route():
    for route in api.app.routes:
        for method in route.methods - {"HEAD", "OPTIONS"}:
            yield method, route.path


async def test_every_route_needs_a_login(browser):
    checked = 0
    for method, path in every_route():
        if path in api.OPEN_PATHS:
            continue
        address = path.replace("{service}", "gmail").replace("{conversation_id}", "1")
        response = await browser.request(method, address, json={"message": "hi"})
        assert response.status_code == 401, (method, path)
        checked += 1
    assert checked >= 8


async def test_create_sign_out_and_sign_in(browser):
    assert (await browser.get("/login")).json() == {"created": False, "signed_in": False}
    created = await browser.post("/login/create", json=DETAILS)
    assert created.status_code == 204
    assert "HttpOnly" in created.headers["set-cookie"]
    assert "samesite=lax" in created.headers["set-cookie"].lower()
    assert (await browser.get("/conversations")).status_code == 200

    old_cookie = browser.cookies[api.COOKIE]
    await browser.post("/logout")
    browser.cookies.set(api.COOKIE, old_cookie)
    assert (await browser.get("/conversations")).status_code == 401

    browser.cookies.clear()
    assert (await browser.post("/login", json={**DETAILS, "username": " asha "})).status_code == 204
    assert (await browser.get("/login")).json() == {"created": True, "signed_in": True}


async def test_only_one_login_can_be_created(browser):
    answers = await asyncio.gather(*(browser.post("/login/create", json=DETAILS) for _ in range(5)))
    assert sorted(answer.status_code for answer in answers) == [204, 409, 409, 409, 409]


async def test_short_password_is_refused(browser):
    response = await browser.post("/login/create", json={"username": "Asha", "password": "short"})
    assert response.status_code == 400
    assert (await browser.get("/login")).json()["created"] is False


async def test_guessing_is_stopped(browser, monkeypatch):
    await login.create_owner(**DETAILS)
    assert (await browser.post("/login", json={**DETAILS, "username": "Someone"})).status_code == 401
    answers = await asyncio.gather(*(browser.post("/login", json=WRONG) for _ in range(8)))
    assert sorted(answer.status_code for answer in answers) == [401] * 4 + [429] * 4
    assert (await browser.post("/login", json=DETAILS)).status_code == 429
    monkeypatch.setattr(login, "WAIT_SECONDS", 0)
    assert (await browser.post("/login", json=DETAILS)).status_code == 204


async def test_expired_session_is_refused(browser, monkeypatch):
    monkeypatch.setattr(login, "SESSION_SECONDS", -1)
    browser.cookies.set(api.COOKIE, await login.start_session())
    assert (await browser.get("/conversations")).status_code == 401


async def test_password_and_token_are_not_saved_as_text(browser):
    await browser.post("/login/create", json=DETAILS)
    async with aiosqlite.connect(db.DB_PATH) as connection:
        dump = "\n".join([line async for line in connection.iterdump()])
    assert DETAILS["password"] not in dump
    assert browser.cookies[api.COOKIE] not in dump


async def test_reset_signs_everyone_out(browser):
    await browser.post("/login/create", json=DETAILS)
    await login.remove_owner()
    assert (await browser.get("/login")).json() == {"created": False, "signed_in": False}


async def test_other_websites_cannot_create_the_login(browser):
    response = await browser.post("/login/create", json=DETAILS, headers={"origin": "https://evil.example"})
    assert response.status_code == 403
