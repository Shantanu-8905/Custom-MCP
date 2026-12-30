import asyncio
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import httpx
from mcp.server.mcpserver.exceptions import ToolError

from my_assistant.google_auth import SERVICES, get_access_token

TIMEZONE = ZoneInfo("Asia/Kolkata")
CALENDAR_URL = "https://www.googleapis.com/calendar/v3/calendars/primary/events"
GMAIL_URL = "https://gmail.googleapis.com/gmail/v1/users/me/messages"


async def get_json(client: httpx.AsyncClient, service: str, url: str, params: dict | list) -> dict:
    name = SERVICES[service]["name"]
    try:
        response = await client.get(url, params=params)
        response.raise_for_status()
    except httpx.HTTPStatusError as error:
        if "SERVICE_DISABLED" in error.response.text or "accessNotConfigured" in error.response.text:
            raise ToolError(f"The {name} API is turned off. Ask the user to enable it in Google Cloud.") from error
        raise ToolError(f"{name} failed with status {error.response.status_code}") from error
    except httpx.RequestError as error:
        raise ToolError(f"Could not reach {name}") from error
    return response.json()


async def google_client(service: str) -> httpx.AsyncClient:
    token = await asyncio.to_thread(get_access_token, service)
    return httpx.AsyncClient(timeout=20, headers={"Authorization": f"Bearer {token}"})


async def list_events(start_date: date, days: int) -> list[dict]:
    start = datetime.combine(start_date, time.min, tzinfo=TIMEZONE)
    params = {
        "timeMin": start.isoformat(),
        "timeMax": (start + timedelta(days=days)).isoformat(),
        "timeZone": str(TIMEZONE),
        "singleEvents": "true",
        "orderBy": "startTime",
        "maxResults": 50,
    }
    async with await google_client("calendar") as client:
        data = await get_json(client, "calendar", CALENDAR_URL, params)
    return [
        {
            "title": event.get("summary", "(No title)"),
            "start": event["start"].get("dateTime", event["start"].get("date")),
            "end": event["end"].get("dateTime", event["end"].get("date")),
            "location": event.get("location", ""),
        }
        for event in data.get("items", [])
    ]


async def find_emails(query: str, limit: int) -> list[dict]:
    details = [("format", "metadata")] + [("metadataHeaders", header) for header in ("From", "Subject", "Date")]
    async with await google_client("gmail") as client:
        found = await get_json(client, "gmail", GMAIL_URL, {"q": query, "maxResults": limit})
        messages = [
            await get_json(client, "gmail", f"{GMAIL_URL}/{item['id']}", details) for item in found.get("messages", [])
        ]
    emails = []
    for message in messages:
        headers = {header["name"].lower(): header["value"] for header in message["payload"].get("headers", [])}
        emails.append(
            {
                "from": headers.get("from", ""),
                "subject": headers.get("subject", "(No subject)"),
                "date": headers.get("date", ""),
                "preview": message.get("snippet", ""),
                "unread": "UNREAD" in message.get("labelIds", []),
            }
        )
    return emails
