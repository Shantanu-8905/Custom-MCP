from urllib.parse import quote, urlencode, urlsplit

from mcp.server.mcpserver.exceptions import ToolError

from my_assistant.maps import CREDIT, search_places
from my_assistant.serpapi import MAX_RESULTS, ask_google
from my_assistant.web import search_web

MAPS = "https://www.google.com/maps"


def card(title: str, detail: str, link: str) -> dict:
    return {"title": title, "detail": detail, "price": "", "link": link}


def map_link(query: str, place_id: str = "") -> str:
    params = {"api": "1", "query": query}
    if place_id:
        params["query_place_id"] = place_id
    return f"{MAPS}/search/?{urlencode(params)}"


def page_cards(pages: list[dict]) -> list[dict]:
    return [
        {
            **card(page["title"], (urlsplit(page["url"]).hostname or "").removeprefix("www."), page["url"]),
            "summary": page["summary"],
        }
        for page in pages
        if page["url"].startswith("https://")
    ]


async def look_up(query: str) -> list[dict]:
    try:
        return await search_places(query)
    except ToolError:
        return []


def pick_places(data: dict) -> list[dict]:
    results = []
    for place in data.get("local_results", [])[:MAX_RESULTS]:
        rating = f"rated {place['rating']} by {place.get('reviews', 'some')} people" if place.get("rating") else ""
        parts = [rating, place.get("open_state"), place.get("price"), place.get("address"), place.get("phone")]
        link = map_link(f"{place['title']}, {place.get('address', '')}", place.get("place_id", ""))
        results.append(card(place["title"], ", ".join(part for part in parts if part), link))
    return results


async def find_nearby(what: str, area: str) -> dict:
    query = f"{what} in {area}"
    places = await ask_google({"engine": "google_maps", "type": "search", "q": query}, pick_places)
    note = "Opening times and phone numbers can be out of date. For something urgent, tell the user to call first."
    if not places:
        found = await look_up(query)
        places = []
        for place in found:
            name, _, address = place["name"].partition(", ")
            places.append(card(name, address, map_link(place["name"])))
        note = (
            "Ratings and opening times are not available now. The last card shows the full list on Google Maps. "
            f"{CREDIT}."
        )
    return {"results": [*places, card(f"All results for {query}", "Google Maps", map_link(query))], "note": note}


def pick_videos(data: dict) -> list[dict]:
    results = []
    for video in data.get("video_results", []):
        link = video.get("link", "")
        if not link.startswith("https://www.youtube.com/"):
            continue
        parts = [video.get("channel", {}).get("name"), video.get("length"), video.get("published_date")]
        results.append(card(video["title"], ", ".join(part for part in parts if part), link))
    return results[:MAX_RESULTS]


async def find_videos(query: str) -> dict:
    videos = await ask_google({"engine": "youtube", "search_query": query}, pick_videos)
    if not videos:
        try:
            videos = page_cards(await search_web(query, ("youtube.com",)))
        except ToolError:
            videos = []
    link = f"https://www.youtube.com/results?{urlencode({'search_query': query})}"
    return {"results": [*videos, card(f"All results for {query}", "YouTube", link)]}


async def food_links(food: str, area: str) -> dict:
    places = f"{food} restaurants in {area}" if area else f"{food} restaurants"
    return {
        "results": [
            card(f"Order {food}", "Swiggy", f"https://www.swiggy.com/search?query={quote(food)}"),
            card("Order on Zomato", f"Search for {food} there", "https://www.zomato.com/"),
            card(places, "Google Maps", map_link(places)),
        ],
        "note": "You cannot place the order. The user opens a card, chooses the food, and pays there.",
    }


async def cab_links(destination: str) -> dict:
    found = await look_up(destination)
    results = []
    if found:
        params = {
            "action": "setPickup",
            "pickup": "my_location",
            "dropoff[formatted_address]": found[0]["name"],
            "dropoff[latitude]": found[0]["latitude"],
            "dropoff[longitude]": found[0]["longitude"],
        }
        link = f"https://m.uber.com/ul/?{urlencode(params, quote_via=quote, safe='[]')}"
        results.append(card(f"Uber to {destination}", found[0]["name"], link))
    directions = f"{MAPS}/dir/?{urlencode({'api': '1', 'destination': destination})}"
    results.append(card(f"Directions to {destination}", "Google Maps", directions))
    return {
        "results": results,
        "note": "You cannot book the cab and do not know the fare. The user opens a card, checks the drop point, and "
        "books there.",
    }
