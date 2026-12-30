# My Assistant

A personal AI assistant with its own tools. You ask a question in plain English, and it decides which tools to use, runs them, and shows each step while it works.

The tools live in an [MCP](https://modelcontextprotocol.io) server, so the same code works in this web app and in Claude Desktop.

**[Try the live demo](https://custom-mcp-server-one.vercel.app/)** or **[watch the 48-second video](demo%20video/my-assistant-demo.mp4)**. Both use sample data.

[![The assistant looking for a petrol pump and showing the results](docs/demo.gif)](https://custom-mcp-server-one.vercel.app/)

![The chat page, showing an answer and the step used to find it](docs/screenshot.png)

## What it can do

| Ask | Tool |
|---|---|
| "What time is it in London?" | `get_current_time` |
| "How many days until Republic Day 2027?" | `days_until` |
| News, health information, jobs, recipes and anything else | `web_search` |
| "What is the latest Python version?" | `web_search` |
| "Where is Shaniwar Wada in Pune?" | `find_place` |
| "How far is Baner from Pune Railway Station?" | `travel_time` |
| "What is on my calendar tomorrow?" | `get_calendar_events` |
| "Find petrol pumps near me" | `search_nearby` |
| "Play a song on YouTube" or "Show me FastAPI videos" | `search_videos` |
| "I want to order biryani" | `order_food` |
| "Get me a cab to Pune Airport" | `book_cab` |
| "Find flights from Pune to Delhi next Friday" | `search_flights` |
| "Find Levi's black t-shirts under ₹1,500" | `search_products` |
| "Which movies are showing in Pune?" | `movies_in_cinemas` |
| "Is this movie good, and where is it playing in Pune?" | `movie_info` |
| "Do I have unread emails from Asha?" | `search_emails` |

The web app also has:

- live steps and answers that appear as they are written, with a Stop button
- cards with an **Open** button for places, videos, flights, products and web sources
- a **Your area** setting in Customize, for questions like "ATM near me"
- a login page, with one login that belongs to you
- a Connections panel to connect and disconnect Google Calendar and Gmail
- saved chats that you can search, reopen, continue, rename, pin, download and delete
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
    MCP --> SerpApi["SerpApi: Google Flights and Shopping"]
    MCP --> Maps["OpenStreetMap and OSRM"]
    MCP --> Google["Google Calendar and Gmail"]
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
SERPAPI_API_KEY=your_serpapi_key
```

`SERPAPI_API_KEY` is optional. The [free plan](https://serpapi.com/pricing) allows 250 searches a month. Without a key, or when 10 searches are left, the app uses free options instead: a Google Flights link, and a web search of Indian shops. **Connections** shows how many searches are left.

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

Open <http://localhost:3000>. The first time, it asks you to create your login. Only one can exist.

If you forget the password, run this in the project folder, then create a new login. Your chats are kept.

```powershell
uv run python -m my_assistant.reset_login
```

### Connect Google Calendar and Gmail

This needs a one-time setup, because Google has to know your copy of the app.

1. In [Google Cloud](https://console.cloud.google.com), create a project and enable the **Google Calendar API** and the **Gmail API**.
2. In **Google Auth Platform**, choose **External**, then add your own Gmail address under **Audience > Test users**.
3. Under **Clients**, create a client of type **Desktop app**. Download its JSON file and save it as `credentials.json` in the project folder.

After that, open **Connections** in the app and click **Connect**. While the Google project is in testing mode, you need to connect again every 7 days.

### Use the tools in Claude Desktop

In Claude Desktop, open **Settings > Developer > Edit Config** and copy the path of the config file. Quit Claude Desktop, then run:

```powershell
uv run python add_to_claude.py "path_to_claude_desktop_config.json"
```

## Put the public demo on Vercel

The live demo is at <https://custom-mcp-server-one.vercel.app/>.

The public demo is the page only, with sample answers. It needs no keys, no backend and no database, so visitors never reach your Gmail, calendar or chats.

1. In [Vercel](https://vercel.com/new), import this repository.
2. Set **Root Directory** to `web`. Keep the other settings, and add no environment variables.
3. Click **Deploy**.

The page switches to demo mode by itself on Vercel. To see it on your computer, run this in `web`:

```powershell
$env:NEXT_PUBLIC_DEMO="1"; npm run dev
```

Close that terminal afterwards to go back to the full version.

## Tests

```powershell
uv run pytest -q
```

The tests use a fake Groq server and a temporary database, so they need no keys and cost nothing.

## Limits

- It runs only on your own computer. It has a login, but it needs more work before it can go online.
- It cannot book, order or pay. Prices can change, so check them on the site.
- The list of movies comes from recent news about releases in India. Open the card to see which ones are playing in your city, and when.
- Travel times do not include traffic and are too short for busy cities.
- Web results can be out of date.
- Groq's free plan limits how many questions you can ask each day.

## Project files

| Path | What it is |
|---|---|
| `src/my_assistant/server.py` | MCP server with the fifteen tools |
| `src/my_assistant/api.py` | Chat backend: model, tool loop and streaming |
| `src/my_assistant/login.py` | Your login, sessions and the limit on wrong tries |
| `src/my_assistant/reset_login.py` | Removes the login if you forget the password |
| `src/my_assistant/chats.py` | Saved chats |
| `src/my_assistant/db.py` | Tables and the search cache |
| `src/my_assistant/maps.py` | Places and routes |
| `src/my_assistant/serpapi.py` | Flights, products and movies, with the free options |
| `src/my_assistant/everyday.py` | Places nearby, videos, food and cab links |
| `src/my_assistant/web.py` | Web search with Tavily |
| `src/my_assistant/google_auth.py` | Google sign-in for the Connections panel |
| `src/my_assistant/google_data.py` | Reads Calendar and Gmail |
| `web/app/` | Login page and chat page |
| `web/app/demo.ts` | Sample answers for the public demo |
| `tests/` | Automatic tests |

## Credits

Map data © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors. Place search uses Nominatim under its [usage policy](https://operations.osmfoundation.org/policies/nominatim/), and routes use the OSRM demo server.
