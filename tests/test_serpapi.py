from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from my_assistant import serpapi
from my_assistant.config import settings

TOMORROW = (datetime.now(ZoneInfo("Asia/Kolkata")).date() + timedelta(days=1)).isoformat()


def flight(price, *airlines):
    legs = [
        {
            "departure_airport": {"id": "PNQ", "time": f"{TOMORROW} 06:10"},
            "arrival_airport": {"id": "DEL", "time": f"{TOMORROW} 08:20"},
            "airline": airline,
            "flight_number": "1",
        }
        for airline in airlines
    ]
    return {"flights": legs, "price": price, "total_duration": 130}


FLIGHTS = {"best_flights": [flight(105432, "IndiGo")], "other_flights": [flight(4999, "Air India", "Akasa")]}
PRODUCTS = {
    "shopping_results": [
        {"title": "Tee", "price": "₹999", "extracted_price": 999, "source": "Myntra", "product_link": "https://g/1"},
        {"title": "Costly", "price": "₹2,999", "extracted_price": 2999, "source": "Ajio", "product_link": "https://g/2"},
        {"title": "Bad link", "price": "₹1", "extracted_price": 1, "source": "X", "product_link": "javascript:alert(1)"},
    ]
}


async def test_flights_are_sorted_by_price(google):
    google["answer"] = FLIGHTS
    found = await serpapi.find_flights("pnq", "del", TOMORROW, "")
    assert [f["price"] for f in found["results"]] == ["₹4,999", "₹1,05,432"]
    assert "1 stop" in found["results"][0]["detail"]
    assert found["results"][1]["detail"].endswith("PNQ 06:10 to DEL 08:20, 2h 10m, nonstop")
    assert google["searches"][0]["type"] == "2"


async def test_round_trip_sends_both_dates(google):
    await serpapi.find_flights("PNQ", "DEL", TOMORROW, TOMORROW)
    assert google["searches"][0]["type"] == "1"
    assert google["searches"][0]["return_date"] == TOMORROW


async def test_same_search_is_paid_for_once(google):
    google["answer"] = FLIGHTS
    await serpapi.find_flights("PNQ", "DEL", TOMORROW, "")
    await serpapi.find_flights("PNQ", "DEL", TOMORROW, "")
    assert len(google["searches"]) == 1


@pytest.mark.parametrize(
    ("origin", "leave", "message"),
    [("Pune", TOMORROW, "airport codes"), ("PNQ", "2020-01-01", "in the past"), ("PNQ", "Friday", "YYYY-MM-DD")],
)
async def test_wrong_flight_details_are_explained(google, origin, leave, message):
    with pytest.raises(ToolError, match=message):
        await serpapi.find_flights(origin, "DEL", leave, "")
    assert google["searches"] == []


async def test_products_respect_the_budget_and_drop_bad_links(google):
    google["answer"] = PRODUCTS
    found = await serpapi.find_products("tee", 1500)
    assert [p["title"] for p in found["results"]] == ["Tee"]


@pytest.mark.parametrize("change", [{"left": 10}, {"status": 429}, {"status": 500}])
async def test_free_options_are_used_when_serpapi_is_not_available(google, change):
    google.update(change)
    products = await serpapi.find_products("tee", 0)
    assert products["results"][0]["detail"] == "myntra.com"
    assert "myntra.com" in google["sites"]
    flights = await serpapi.find_flights("PNQ", "DEL", TOMORROW, "")
    assert flights["results"][0]["link"].startswith("https://www.google.com/travel/flights?q=")
    if "left" in change:
        assert google["searches"] == []


async def test_works_without_a_key(google, monkeypatch):
    monkeypatch.setattr(settings, "serpapi_api_key", "")
    assert (await serpapi.find_products("tee", 0))["results"]
    assert google["searches"] == []


async def test_showtimes(google):
    cinema = {"name": "PVR", "showing": [{"time": ["6:00pm", "9:00pm"], "type": "IMAX"}]}
    google["answer"] = {"showtimes": [{"day": "Today", "theaters": [cinema]}]}
    found = await serpapi.find_movie("Dune", "Pune")
    assert found["showtimes"] == [{"cinema": "PVR", "day": "Today", "times": ["6:00pm", "9:00pm"]}]
    google["answer"] = {}
    assert "Do not guess times" in (await serpapi.find_movie("Other", "Pune"))["note"]


async def test_movies_in_cinemas_use_only_recent_articles(google):
    found = await serpapi.find_movies_in_cinemas("Pune")
    assert google["tavily"]["topic"] == "news"
    assert google["tavily"]["filter_by_published_date"] is True
    assert google["tavily"]["start_date"] < TOMORROW
    assert found["articles"][0]["title"] == "Tee page"
    assert found["results"][0]["link"] == "https://www.google.com/search?q=Movies%20in%20Pune%20showtimes%20today"
    assert google["searches"] == []


async def test_cinema_card_is_shown_when_search_fails(monkeypatch):
    async def broken_search(*args, **options):
        raise ToolError("Could not reach the search service")

    monkeypatch.setattr(serpapi, "search_web", broken_search)
    found = await serpapi.find_movies_in_cinemas("Pune")
    assert found["articles"] == []
    assert len(found["results"]) == 1


async def test_key_is_never_shown(google, caplog):
    caplog.set_level("DEBUG")
    google.update({"status": 401, "answer": {"error": "Invalid API key"}})
    with pytest.raises(ToolError) as problem:
        await serpapi.find_products("tee", 0)
    assert "SERPAPI_API_KEY" in str(problem.value)
    assert google["key"] not in caplog.text


async def test_cards_are_streamed_and_saved(google, monkeypatch):
    from test_api import ask, events, groq_reply, make_client, use_fake_groq

    google["answer"] = PRODUCTS
    function = {"name": "search_products", "arguments": '{"query": "tee"}'}
    call = {"index": 0, "id": "1", "type": "function", "function": function}
    use_fake_groq(monkeypatch, [groq_reply({"tool_calls": [call]}), groq_reply({"content": "Two options"})])
    steps = events(await ask("Find a tee"))
    cards = next(step["cards"] for step in steps if step["type"] == "tool_done")
    assert [card["title"] for card in cards] == ["Tee", "Costly"]
    async with make_client() as client:
        saved = (await client.get(f"/conversations/{steps[-1]['conversation_id']}")).json()
        await client.delete(f"/conversations/{steps[-1]['conversation_id']}")
    assert saved[0]["cards"] == []
    assert saved[1]["cards"] == cards
