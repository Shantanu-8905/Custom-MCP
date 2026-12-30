import asyncio
from datetime import date, datetime
from zoneinfo import ZoneInfo

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from my_assistant.db import create_tables
from my_assistant.everyday import cab_links, find_nearby, find_videos, food_links, page_cards
from my_assistant.google_data import find_emails, list_events
from my_assistant.maps import get_route, search_places
from my_assistant.serpapi import (
    find_flights,
    find_movie,
    find_movies_in_cinemas,
    find_products,
)
from my_assistant.web import search_web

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
async def web_search(query: str) -> dict:
    """Search the web for anything the other tools do not cover, such as news, facts, health information, jobs, recipes or how-to guides."""
    return {"results": page_cards(await search_web(query))}


@mcp.tool()
async def find_place(query: str) -> list[dict]:
    """Find the address of one named place on OpenStreetMap. Include the city, for example Shaniwar Wada, Pune."""
    return await search_places(query)


@mcp.tool()
async def travel_time(origin: str, destination: str) -> dict:
    """Get the driving distance and time between two places. Include the city in both. The time does not include live traffic, so tell the user that."""
    return await get_route(origin, destination)


@mcp.tool()
async def get_calendar_events(start_date: str, days: int = 1) -> list[dict]:
    """Read the user's Google Calendar. start_date must be in YYYY-MM-DD format. days is how many days to include, from 1 to 31. Check today's date first if the user says today or tomorrow."""
    if not 1 <= days <= 31:
        raise ToolError("days must be between 1 and 31")
    try:
        start = date.fromisoformat(start_date)
    except ValueError as error:
        raise ToolError("start_date must be in YYYY-MM-DD format, for example 2027-01-26") from error
    return await list_events(start, days)


@mcp.tool()
async def search_emails(query: str, limit: int = 5) -> list[dict]:
    """Search the user's Gmail. Returns sender, subject, date and a short preview, not the full email. query uses Gmail search words, for example is:unread, from:name, subject:invoice or newer_than:7d. limit is from 1 to 10."""
    if not 1 <= limit <= 10:
        raise ToolError("limit must be between 1 and 10")
    return await find_emails(query, limit)


@mcp.tool()
async def search_flights(origin: str, destination: str, outbound_date: str, return_date: str = "") -> dict:
    """Find flights and prices in rupees. origin and destination are 3-letter airport codes, for example PNQ and DEL. Dates must be in YYYY-MM-DD format. Leave return_date empty for a one-way trip. Check today's date first if the user says a day like Friday."""
    return await find_flights(origin, destination, outbound_date, return_date)


@mcp.tool()
async def search_products(query: str, max_price: int = 0) -> dict:
    """Find products to buy in India, with prices and shops. Put the brand, item, color and size in query, for example Levi's black t-shirt men. max_price is in rupees, and 0 means no limit."""
    if max_price < 0:
        raise ToolError("max_price cannot be negative")
    return await find_products(query, max_price)


@mcp.tool()
async def movie_info(title: str, city: str = "") -> dict:
    """Get reviews of one named movie. Give a city only when the user wants to know where or when it is playing."""
    return await find_movie(title, city)


@mcp.tool()
async def movies_in_cinemas(city: str) -> dict:
    """List movies now in cinemas. Use this when the user asks what is playing or showing in a city and does not name a movie."""
    return await find_movies_in_cinemas(city)


@mcp.tool()
async def search_nearby(what: str, area: str) -> dict:
    """Find places of one kind in an area, for example restaurants, lounges, petrol pumps, banks, ATMs, hospitals or medical shops. Returns ratings, opening times and phone numbers. Include the city in area, for example Baner, Pune."""
    return await find_nearby(what, area)


@mcp.tool()
async def search_videos(query: str) -> dict:
    """Find YouTube videos, songs, trailers and tutorials."""
    return await find_videos(query)


@mcp.tool()
async def order_food(food: str, area: str = "") -> dict:
    """Get links to order a dish or from a restaurant for delivery. It does not place the order."""
    return await food_links(food, area)


@mcp.tool()
async def book_cab(destination: str) -> dict:
    """Get links to book a cab to a place. Include the city in destination. It does not book the cab."""
    return await cab_links(destination)


def main() -> None:
    asyncio.run(create_tables())
    mcp.run()


if __name__ == "__main__":
    main()
