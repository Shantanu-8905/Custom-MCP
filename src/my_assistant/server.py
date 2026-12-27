from datetime import date, datetime
from zoneinfo import ZoneInfo

import httpx
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from my_assistant.config import settings

mcp = MCPServer("my-assistant")

@mcp.tool()
def get_current_time(timezone: str = "Asia/Kolkata") -> str:
    """Get the current date and time in a timezone, for example Asia/Kolkata."""
    now = datetime.now(ZoneInfo(timezone))
    return now.strftime("%A, %d %B %Y, %I:%M %p")

# @mcp.tool()
# def days_until(target_date: str) -> int:
#     """____"""
#     today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
#     target = "2027-01-26"
#     return (a - b).days

@mcp.tool()
def days_until(target_date: str) -> int:
    """Get the number of days from today until a date. The date must be in YYYY-MM-DD format, for example 2027-01-26."""
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    target = date.fromisoformat(target_date)
    return (target - today).days

@mcp.tool()
async def web_search(query: str) -> list[dict]:
    """Search the web for current information. Returns the title, URL and a short summary of each result."""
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
    return [{"title": r["title"], "url": r["url"], "summary": r["content"]} for r in results]

def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()