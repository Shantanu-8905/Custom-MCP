import asyncio
from datetime import date, datetime
from zoneinfo import ZoneInfo

import httpx
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from my_assistant.config import settings
from my_assistant.db import create_tables, get_cached_search, save_search
from my_assistant.maps import get_route, search_places

mcp = MCPServer("my-assistant")


@mcp.tool()
def get_current_time(timezone: str = "Asia/Kolkata") -> str:
    """Get the current date and time in a timezone, for example Asia/Kolkata."""
    now = datetime.now(ZoneInfo(timezone))
    return now.strftime("%A, %d %B %Y, %I:%M %p")


@mcp.tool()
def days_until(target_date: str) -> int:
    """Get the number of days from today until a date. The date must be in YYYY-MM-DD format, for example 2027-01-26."""
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    try:
        target = date.fromisoformat(target_date)
    except ValueError as error:
        raise ToolError("Date must be in YYYY-MM-DD format, for example 2027-01-26") from error
    return (target - today).days


@mcp.tool()
async def web_search(query: str) -> list[dict]:
    """Search the web for current information. Returns the title, URL and a short summary of each result."""
    cache_key = query.strip().lower()
    cached = await get_cached_search(cache_key)
    if cached is not None:
        return cached

    async with httpx.AsyncClient(timeout=20) as client:
        try:
            response = await client.post(
                "https://api.tavily.com/search",
                headers={"Authorization": f"Bearer {settings.tavily_api_key}"},
                json={"query": query, "max_results": 5},
            )
            response.raise_for_status()
        except httpx.HTTPStatusError as error:
            raise ToolError(f"Search failed with status {error.response.status_code}") from error
        except httpx.RequestError as error:
            raise ToolError("Could not reach the search service") from error

    results = response.json()["results"]
    cleaned = [{"title": r["title"], "url": r["url"], "summary": r["content"]} for r in results]
    await save_search(cache_key, cleaned)
    return cleaned

@mcp.tool()
async def find_place(query: str) -> list[dict]:
    """Find places by name or address on OpenStreetMap. Include the city, for example Shaniwar Wada, Pune."""
    return await search_places(query)


@mcp.tool()
async def travel_time(origin: str, destination: str) -> dict:
    """Get the driving distance and time between two places. Include the city in both. The time does not include live traffic, so tell the user that."""
    return await get_route(origin, destination)

def main() -> None:
    asyncio.run(create_tables())
    mcp.run()


if __name__ == "__main__":
    main()