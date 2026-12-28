import asyncio

import httpx
from mcp.server.mcpserver.exceptions import ToolError

from my_assistant.config import settings
from my_assistant.db import get_cached_search, save_search

HEADERS = {"User-Agent": "my-assistant/0.1 (personal learning project)"}
CREDIT = "Map data © OpenStreetMap contributors"
map_lock = asyncio.Lock()


async def get_json(url: str, params: dict) -> dict | list:
    async with map_lock, httpx.AsyncClient(timeout=20, headers=HEADERS) as client:
        try:
            response = await client.get(url, params=params)
            response.raise_for_status()
        except httpx.HTTPStatusError as error:
            raise ToolError(f"Map service failed with status {error.response.status_code}") from error
        except httpx.RequestError as error:
            raise ToolError("Could not reach the map service") from error
        finally:
            await asyncio.sleep(1)
    return response.json()


async def search_places(query: str) -> list[dict]:
    cache_key = f"place:{query.strip().lower()}"
    cached = await get_cached_search(cache_key)
    if cached is not None:
        return cached

    results = await get_json(settings.place_search_url, {"q": query, "format": "jsonv2", "limit": 5})
    places = [
        {
            "name": r["display_name"],
            "latitude": float(r["lat"]),
            "longitude": float(r["lon"]),
            "credit": CREDIT,
        }
        for r in results
    ]
    await save_search(cache_key, places)
    return places


async def get_route(origin: str, destination: str) -> dict:
    points = []
    for query in (origin, destination):
        places = await search_places(query)
        if not places:
            raise ToolError(f"Could not find '{query}'. Try adding the city, for example 'Baner, Pune'")
        points.append(places[0])

    start, end = points
    coordinates = f"{start['longitude']},{start['latitude']};{end['longitude']},{end['latitude']}"
    data = await get_json(f"{settings.route_url}/{coordinates}", {"overview": "false"})
    route = data["routes"][0]
    return {
        "from": start["name"],
        "to": end["name"],
        "distance_km": round(route["distance"] / 1000, 1),
        "minutes_without_traffic": round(route["duration"] / 60),
        "credit": CREDIT,
    }