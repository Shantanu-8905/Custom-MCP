# My Assistant

A personal AI assistant with its own tools. You ask a question in plain English, and it decides which tools to use, runs them, and shows each step while it works.

The tools live in an [MCP](https://modelcontextprotocol.io) server, so the same code works in this web app and in Claude Desktop.

![The chat page, showing an answer and the step used to find it](docs/screenshot.png)

## What it can do

| Ask | Tool |
|---|---|
| "What time is it in London?" | `get_current_time` |
| "How many days until Republic Day 2027?" | `days_until` |
| "What is the latest Python version?" | `web_search` |
| "Where is Shaniwar Wada in Pune?" | `find_place` |
| "How far is Baner from Pune Railway Station?" | `travel_time` |

The web app also has:

- live steps and answers that appear as they are written, with a Stop button
- saved chats that you can search, reopen, continue, download and delete
- themes, colors, text size, a custom assistant name and a sidebar you can hide

## How it works

```mermaid
flowchart LR
    Page["Next.js page"] -->|question| API["FastAPI backend"]
    API -->|events, one per line| Page
    API <-->|chat and tool requests| Groq["Groq: gpt-oss-120b"]
    API --> MCP["MCP server"]
    Claude["Claude Desktop"] --> MCP
    MCP --> Search["Tavily search"]
    MCP --> Maps["OpenStreetMap and OSRM"]
    API --> DB[("SQLite")]
    MCP --> DB
```

1. The page sends your question to `POST /chat`.
2. The backend loads the last 10 messages and sends them to the model with the list of tools.
3. If the model asks for a tool, the backend runs it through the MCP server and sends back the result. This can repeat up to 6 times.
4. Each step is streamed to the page as one line of JSON: `thinking`, `tool`, `tool_done`, `text`, then `done`.
5. The finished answer is saved in SQLite. A stopped or failed answer is not saved.

## Built with

Python 3.14, FastAPI, the MCP Python SDK, Groq, SQLite, Next.js 16, React 19, TypeScript and Tailwind CSS 4.

## Run it

You need [uv](https://docs.astral.sh/uv/), Node.js 22 or newer, a [Groq key](https://console.groq.com/keys) and a [Tavily key](https://tavily.com). Both have free plans.

Create a file named `.env` in the project folder:

```
GROQ_API_KEY=your_groq_key
TAVILY_API_KEY=your_tavily_key
```

Start the backend:

```powershell
uv sync
uv run uvicorn my_assistant.api:app --reload
```

Start the page in a second terminal:

```powershell
cd web
npm install
npm run dev
```

Open <http://localhost:3000>.

### Use the tools in Claude Desktop

In Claude Desktop, open **Settings > Developer > Edit Config** and copy the path of the config file. Quit Claude Desktop, then run:

```powershell
uv run python add_to_claude.py "path_to_claude_desktop_config.json"
```

## Tests

```powershell
uv run pytest -q
```

The tests use a fake Groq server and a temporary database, so they need no keys and cost nothing.

## Limits

- It runs only on your own computer. There is no login yet, so do not put it online. See [SECURITY.md](SECURITY.md).
- Travel times do not include traffic and are too short for busy cities.
- Web results can be out of date.
- Groq's free plan limits how many questions you can ask each day.

## Project files

| Path | What it is |
|---|---|
| `src/my_assistant/server.py` | MCP server with the five tools |
| `src/my_assistant/api.py` | Chat backend: model, tool loop and streaming |
| `src/my_assistant/chats.py` | Saved chats |
| `src/my_assistant/db.py` | Tables and the search cache |
| `src/my_assistant/maps.py` | Places and routes |
| `src/my_assistant/google_auth.py` | Google login, for the planned Calendar tool |
| `web/app/` | Chat page |
| `tests/` | Automatic tests |

Recent changes are in [CHANGELOG.md](CHANGELOG.md). Notes for AI coding agents are in [AGENTS.md](AGENTS.md).

## Credits

Map data © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors. Place search uses Nominatim under its [usage policy](https://operations.osmfoundation.org/policies/nominatim/), and routes use the OSRM demo server.
