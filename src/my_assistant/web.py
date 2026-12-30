from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import httpx
from mcp.server.mcpserver.exceptions import ToolError

from my_assistant.config import settings
from my_assistant.db import get_cached_search, save_search


async def search_web(query: str, sites: tuple[str, ...] = (), recent_days: int = 0) -> list[dict]:
    cache_key = " ".join([query.strip().lower(), *sites])
    if recent_days:
        cache_key = f"news {recent_days}: {cache_key}"
    cached = await get_cached_search(cache_key)
    if cached is not None:
        return cached

    details = {"query": query, "max_results": 5}
    if sites:
        details["include_domains"] = list(sites)
    if recent_days:
        oldest = datetime.now(ZoneInfo("Asia/Kolkata")).date() - timedelta(days=recent_days)
        details |= {"topic": "news", "start_date": oldest.isoformat(), "filter_by_published_date": True}
    async with httpx.AsyncClient(timeout=20) as client:
        try:
            response = await client.post(
                "https://api.tavily.com/search",
                headers={"Authorization": f"Bearer {settings.tavily_api_key}"},
                json=details,
            )
            response.raise_for_status()
        except httpx.HTTPStatusError as error:
            raise ToolError(f"Search failed with status {error.response.status_code}") from error
        except httpx.RequestError as error:
            raise ToolError("Could not reach the search service") from error

    results = response.json()["results"]
    cleaned = [{"title": r["title"], "url": r["url"], "summary": r["content"]} for r in results]
    if recent_days:
        for page, result in zip(cleaned, results, strict=True):
            page["published"] = result.get("published_date", "")
    await save_search(cache_key, cleaned)
    return cleaned
