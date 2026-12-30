import json
from urllib.parse import parse_qs, urlsplit

import pytest
from test_api import ask, events, groq_reply, make_client, use_fake_groq

from my_assistant import api, everyday

PLACE = {"name": "Phoenix Marketcity, Viman Nagar, Pune", "latitude": 18.56, "longitude": 73.91}


@pytest.fixture
def places(monkeypatch):
    found = [PLACE]

    async def fake_search(query):
        return found

    monkeypatch.setattr(everyday, "search_places", fake_search)
    return found


def question(link):
    return {name: values[0] for name, values in parse_qs(urlsplit(link).query).items()}


async def test_nearby_places_have_details_and_a_map_link(google):
    pump = {"title": "HP Pump", "rating": 4.4, "reviews": 90, "open_state": "Open 24 hours", "address": "Baner Road"}
    google["answer"] = {"local_results": [{**pump, "phone": "020 1234", "place_id": "abc"}]}
    found = await everyday.find_nearby("petrol pump", "Baner, Pune")
    first, everything = found["results"]
    assert first["detail"] == "rated 4.4 by 90 people, Open 24 hours, Baner Road, 020 1234"
    assert question(first["link"]) == {"api": "1", "query": "HP Pump, Baner Road", "query_place_id": "abc"}
    assert question(everything["link"])["query"] == "petrol pump in Baner, Pune"
    assert google["searches"][0]["q"] == "petrol pump in Baner, Pune"


async def test_nearby_uses_openstreetmap_without_serpapi(google, places):
    google["left"] = 0
    found = await everyday.find_nearby("mall", "Pune")
    assert found["results"][0]["title"] == "Phoenix Marketcity"
    assert "Google Maps" in found["note"]


async def test_videos_link_only_to_youtube(google):
    video = {"title": "Song", "channel": {"name": "Label"}, "length": "4:10", "link": "https://www.youtube.com/watch?v=1"}
    google["answer"] = {"video_results": [video, {"title": "Bad", "link": "https://evil.example"}]}
    found = await everyday.find_videos("song")
    assert [item["title"] for item in found["results"]] == ["Song", "All results for song"]
    assert found["results"][0]["detail"] == "Label, 4:10"


async def test_cab_link_has_the_drop_point(places):
    uber = (await everyday.cab_links("Phoenix Marketcity, Pune"))["results"][0]
    details = question(uber["link"])
    assert details["dropoff[latitude]"] == "18.56"
    assert details["dropoff[formatted_address]"] == PLACE["name"]


async def test_cab_still_gives_directions_when_the_place_is_unknown(places):
    places.clear()
    results = (await everyday.cab_links("Nowhere"))["results"]
    assert [item["detail"] for item in results] == ["Google Maps"]


async def test_food_links_are_safe_for_any_text(places):
    results = (await everyday.food_links("biryani & raita", "Pune"))["results"]
    assert question(results[0]["link"]) == {"query": "biryani & raita"}


async def test_web_search_shows_its_sources(google, monkeypatch):
    function = {"name": "web_search", "arguments": '{"query": "news"}'}
    call = {"index": 0, "id": "1", "type": "function", "function": function}
    use_fake_groq(monkeypatch, [groq_reply({"tool_calls": [call]}), groq_reply({"content": "Here"})])
    done = next(step for step in events(await ask("News?")) if step["type"] == "tool_done")
    assert done["cards"][0]["detail"] == "myntra.com"


async def test_area_is_given_to_the_model(monkeypatch):
    requests = use_fake_groq(monkeypatch, [groq_reply({"content": "Hi"}), groq_reply({"content": "Hi"})])
    async with make_client() as client:
        await client.post("/chat", json={"message": "ATM near me", "area": "Baner,\n Pune"})
    await ask("ATM near me")
    first, second = (request["messages"][0]["content"] for request in requests)
    assert "usual area is Baner, Pune." in first
    assert "do not know where the user is" in second


def test_plain_text_results_have_no_cards():
    assert api.read_cards("get_current_time", "Wednesday, 7:51 PM") == []
    assert api.read_cards("days_until", "27") == []
    assert api.read_cards("find_place", json.dumps([{"name": "Pune"}])) == []
