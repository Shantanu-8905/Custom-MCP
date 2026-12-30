import json
import logging
from collections.abc import Callable
from datetime import date, datetime
from urllib.parse import quote, urlsplit
from zoneinfo import ZoneInfo

import httpx
from mcp.server.mcpserver.exceptions import ToolError

from my_assistant.config import settings
from my_assistant.db import get_cached_search, save_search
from my_assistant.web import search_web

logging.getLogger("httpx").setLevel(logging.WARNING)

INDIA = {"gl": "in", "hl": "en"}
KEEP_IN_RESERVE = 10
MAX_RESULTS = 5
CINEMA_DAYS = 21
SHOPS = ("myntra.com", "ajio.com", "amazon.in", "flipkart.com", "tatacliq.com")
CHECK_PRICE = "Prices change. Tell the user to check the final price on the site before paying."


async def get_json(path: str, params: dict) -> dict | None:
    try:
        async with httpx.AsyncClient(timeout=45) as client:
            response = await client.get(
                f"{settings.serpapi_url}/{path}", params={**params, "api_key": settings.serpapi_api_key}
            )
            data = response.json()
    except (httpx.RequestError, ValueError):
        return None
    if response.status_code == 401:
        raise ToolError("SerpApi did not accept the key. Check SERPAPI_API_KEY in .env")
    if response.status_code == 400:
        raise ToolError(f"SerpApi could not run this search: {data.get('error', 'unknown problem')}")
    return data if response.status_code == 200 else None


async def searches_left() -> int | None:
    if not settings.serpapi_api_key:
        return None
    account = await get_json("account.json", {})
    return account.get("plan_searches_left") if account else None


async def ask_google(params: dict, pick: Callable[[dict], list[dict]]) -> list[dict] | None:
    cache_key = f"serpapi:{json.dumps(params, sort_keys=True)}"
    cached = await get_cached_search(cache_key)
    if cached is not None:
        return cached

    left = await searches_left()
    if left is None or left <= KEEP_IN_RESERVE:
        return None
    data = await get_json("search.json", {**INDIA, **params})
    if data is None:
        return None
    results = pick(data)
    await save_search(cache_key, results)
    return results


def rupees(amount: float) -> str:
    digits = str(round(amount))
    start, end = digits[:-3], digits[-3:]
    while len(start) > 2:
        start, end = start[:-2], f"{start[-2:]},{end}"
    return f"₹{start},{end}" if start else f"₹{end}"


def hours(minutes: int) -> str:
    return f"{minutes // 60}h {minutes % 60}m"


def describe_times(start: dict, end: dict) -> str:
    leaves, lands = datetime.fromisoformat(start["time"]), datetime.fromisoformat(end["time"])
    days = (lands.date() - leaves.date()).days
    later = f" (+{days} day{'s' if days > 1 else ''})" if days > 0 else ""
    return f"{leaves.day} {leaves:%b}, {start['id']} {leaves:%H:%M} to {end['id']} {lands:%H:%M}{later}"


def pick_flights(data: dict) -> list[dict]:
    options = [o for o in data.get("best_flights", []) + data.get("other_flights", []) if o.get("price")]
    results = []
    for option in sorted(options, key=lambda o: o["price"])[:MAX_RESULTS]:
        legs = option["flights"]
        start, end = legs[0]["departure_airport"], legs[-1]["arrival_airport"]
        stops = len(legs) - 1
        stop_text = "nonstop" if stops == 0 else f"{stops} stop{'s' if stops > 1 else ''}"
        results.append(
            {
                "title": ", ".join(f"{leg['airline']} {leg.get('flight_number', '')}".strip() for leg in legs),
                "detail": f"{describe_times(start, end)}, {hours(option['total_duration'])}, {stop_text}",
                "price": rupees(option["price"]),
            }
        )
    return results


def read_date(text: str) -> date:
    try:
        day = date.fromisoformat(text)
    except ValueError as error:
        raise ToolError("Dates must be in YYYY-MM-DD format, for example 2027-01-26") from error
    if day < datetime.now(ZoneInfo("Asia/Kolkata")).date():
        raise ToolError(f"{text} is in the past. Check today's date and try again")
    return day


async def find_flights(origin: str, destination: str, leave: str, come_back: str) -> dict:
    origin, destination = origin.strip().upper(), destination.strip().upper()
    if not all(len(code) == 3 and code.isascii() and code.isalpha() for code in (origin, destination)):
        raise ToolError("Use 3-letter airport codes, for example PNQ for Pune")
    params = {
        "engine": "google_flights",
        "departure_id": origin,
        "arrival_id": destination,
        "outbound_date": read_date(leave).isoformat(),
        "currency": "INR",
        "sort_by": "2",
        "type": "2",
    }
    words = f"one way flights from {origin} to {destination} on {params['outbound_date']}"
    if come_back:
        if read_date(come_back) < read_date(leave):
            raise ToolError("The return date is before the outbound date")
        params |= {"type": "1", "return_date": come_back}
        words = f"flights from {origin} to {destination} on {params['outbound_date']} through {come_back}"
    link = f"https://www.google.com/travel/flights?q={quote(words)}"

    flights = await ask_google(params, pick_flights)
    if flights is None:
        card = {"title": f"{origin} to {destination}", "detail": "See prices on Google Flights", "price": ""}
        return {
            "results": [{**card, "link": link}],
            "note": "Live prices are not available now. Tell the user to use the link. Do not guess any prices.",
        }
    note = CHECK_PRICE if flights else "No flights were found for this date."
    if come_back:
        note += " These are the outbound flights. Google normally shows the total for both ways."
    return {"results": [{**flight, "link": link} for flight in flights], "note": note}


def pick_products(data: dict) -> list[dict]:
    results = []
    for item in data.get("shopping_results", []):
        link = item.get("product_link") or item.get("link") or ""
        if not link.startswith("https://") or not item.get("price"):
            continue
        rating = f", rated {item['rating']} by {item.get('reviews', 'some')} people" if item.get("rating") else ""
        results.append(
            {
                "title": item["title"],
                "detail": f"{item.get('source', 'Unknown shop')}{rating}",
                "price": item["price"],
                "amount": item.get("extracted_price"),
                "link": link,
            }
        )
    return results[:20]


async def find_products(query: str, max_price: int) -> dict:
    params = {"engine": "google_shopping", "q": query}
    if max_price:
        params["max_price"] = str(max_price)
    products = await ask_google(params, pick_products)
    if products is None:
        words = f"{query} under {max_price} rupees" if max_price else query
        pages = await search_web(f"{words} buy online India", SHOPS)
        return {
            "results": [
                {
                    "title": page["title"],
                    "detail": (urlsplit(page["url"]).hostname or "").removeprefix("www."),
                    "price": "",
                    "link": page["url"],
                    "summary": page["summary"][:300],
                }
                for page in pages
                if page["url"].startswith("https://")
            ],
            "note": "Live prices are not available now. Any price in a summary may be old, so say that.",
        }
    if max_price:
        products = [p for p in products if p["amount"] is None or p["amount"] <= max_price]
    chosen = [{key: value for key, value in p.items() if key != "amount"} for p in products[:MAX_RESULTS]]
    return {"results": chosen, "note": CHECK_PRICE if chosen else "No products were found."}


def pick_showtimes(data: dict) -> list[dict]:
    days = data.get("showtimes") or [{}]
    return [
        {
            "cinema": cinema["name"],
            "day": days[0].get("day", ""),
            "times": [time for showing in cinema.get("showing", []) for time in showing.get("time", [])][:8],
        }
        for cinema in days[0].get("theaters", [])[:6]
    ]


def showtimes_card(words: str) -> dict:
    link = f"https://www.google.com/search?q={quote(f'{words} showtimes today')}"
    return {"title": words, "detail": "See cinemas and show times on Google", "price": "", "link": link}


async def find_movie(title: str, city: str) -> dict:
    reviews = await search_web(f"{title} movie review rating")
    result = {"reviews": [{**review, "summary": review["summary"][:500]} for review in reviews[:4]]}
    if city:
        params = {"engine": "google", "q": f"{title} movie showtimes {city}"}
        result["showtimes"] = await ask_google(params, pick_showtimes) or []
        result["results"] = [showtimes_card(f"{title} in {city}")]
        if not result["showtimes"]:
            result["note"] = "No show times were found. Tell the user to use the card's link. Do not guess times."
    return result


async def find_movies_in_cinemas(city: str) -> dict:
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    try:
        articles = await search_web(
            "new movies in theatres this week India Hindi English Marathi release date", recent_days=CINEMA_DAYS
        )
    except ToolError:
        articles = []
    return {
        "results": [showtimes_card(f"Movies in {city}")],
        "articles": [{**article, "summary": article["summary"][:900]} for article in articles],
        "note": f"Today is {today}. List the films from these articles with language and release date. Include only "
        f"films released in India on or before today. Say that these are recent releases across India, and that the "
        f"card shows which ones are playing in {city}. If there are no films here, say so. "
        "Do not add films from memory.",
    }
