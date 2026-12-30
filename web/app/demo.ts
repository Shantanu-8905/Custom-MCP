import type { StreamEvent } from "./api";
import type { Card } from "./cards";
import type { SavedChat } from "./chat-row";
import type { Message } from "./reply";

type Sample = {
  topic: string;
  question: string;
  words: RegExp;
  thought: string;
  tool: string;
  arguments: Record<string, string>;
  reply: string;
  cards?: Card[];
};

export const isDemo = process.env.NEXT_PUBLIC_DEMO === "1";
export const repository = "https://github.com/Shantanu-8905/Custom-MCP";

const map = (query: string) => `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(query)}`;
const flights = "https://www.google.com/travel/flights?q=flights%20from%20PNQ%20to%20DEL";
const shop = "https://www.google.com/search?q=black%20cotton%20t-shirt";
const videos = "https://www.youtube.com/results?search_query=learn+FastAPI";

export const samples: Sample[] = [
  {
    topic: "Nearby",
    question: "Find a petrol pump near me",
    words: /petrol|pump|fuel|near|restaurant|hospital|atm|bank/i,
    thought: "The user wants places nearby, so I should search the map around their area.",
    tool: "search_nearby",
    arguments: { what: "petrol pump", area: "Baner, Pune" },
    reply:
      "Sample Fuel Station is the best choice. It has the highest rating and is open all day. City Fuel Point is closer to the highway, but it closes at 11 PM.",
    cards: [
      { title: "Sample Fuel Station", detail: "Rated 4.4, open 24 hours, Baner Road", price: "", link: map("petrol pump in Baner, Pune") },
      { title: "City Fuel Point", detail: "Rated 4.1, closes at 11 PM, Balewadi", price: "", link: map("petrol pump in Balewadi, Pune") },
    ],
  },
  {
    topic: "Flights",
    question: "Find flights from Pune to Delhi next Friday",
    words: /flight|fly|airport/i,
    thought: "I need the airport codes for Pune and Delhi, then I can compare the prices.",
    tool: "search_flights",
    arguments: { origin: "PNQ", destination: "DEL", outbound_date: "next Friday" },
    reply:
      "The 9:40 flight is the cheapest at ₹5,410. The 10:05 flight costs ₹830 more but is 25 minutes shorter. Prices change, so check before you pay.",
    cards: [
      { title: "Sample Air 101", detail: "PNQ 09:40 to DEL 12:20, 2h 40m, nonstop", price: "₹5,410", link: flights },
      { title: "Demo Airways 22", detail: "PNQ 10:05 to DEL 12:20, 2h 15m, nonstop", price: "₹6,240", link: flights },
    ],
  },
  {
    topic: "Calendar",
    question: "What is on my calendar tomorrow?",
    words: /calendar|meeting|schedule|event|tomorrow/i,
    thought: "This needs the user's calendar for tomorrow.",
    tool: "get_calendar_events",
    arguments: { start_date: "tomorrow" },
    reply:
      "You have three events tomorrow:\n\n10:00 AM: Project review\n1:00 PM: Lunch with Asha\n4:30 PM: Mock interview\n\nYou are free from 11 AM to 1 PM.",
  },
  {
    topic: "Shopping",
    question: "Find black t-shirts under ₹1,500",
    words: /shirt|buy|shop|price|shoe/i,
    thought: "I should search the shops with a price limit of 1500 rupees.",
    tool: "search_products",
    arguments: { query: "black t-shirt", max_price: "1500" },
    reply: "The slim fit one is cheaper and has more reviews, so I would start there. Check the size guide before you order.",
    cards: [
      { title: "Black cotton t-shirt, slim fit", detail: "Sample Shop, rated 4.3 by 1,204 people", price: "₹799", link: shop },
      { title: "Black crew neck t-shirt, regular fit", detail: "Demo Store, rated 4.1 by 88 people", price: "₹949", link: shop },
    ],
  },
  {
    topic: "Videos",
    question: "Show me videos to learn FastAPI",
    words: /video|youtube|song|learn|trailer/i,
    thought: "YouTube is the right place for tutorials.",
    tool: "search_videos",
    arguments: { query: "learn FastAPI" },
    reply: "Start with the full course if you are new. The short one is good if you already know Python.",
    cards: [
      { title: "FastAPI full course for beginners", detail: "Sample Channel, 3:12:05", price: "", link: videos },
      { title: "Build an API in 20 minutes", detail: "Demo Coding, 20:14", price: "", link: videos },
    ],
  },
  {
    topic: "Email",
    question: "Do I have any unread emails from today?",
    words: /mail|inbox|unread/i,
    thought: "I should search the inbox for unread messages from today.",
    tool: "search_emails",
    arguments: { query: "is:unread newer_than:1d" },
    reply: "You have two unread emails. Asha shared the project notes, and the training team moved Friday's session to 3 PM.",
  },
];

const FALLBACK =
  "This public demo has sample answers only, so I can't answer that one. Start a new chat and try one of the examples. The full version uses a live AI model and real search results, and its code is on GitHub.";

type DemoChat = SavedChat & { messages: Message[]; updated: number };
let chats: DemoChat[] = [];
let count = 0;

function listChats(): SavedChat[] {
  return [...chats]
    .sort((a, b) => Number(b.pinned) - Number(a.pinned) || b.updated - a.updated)
    .map(({ id, title, pinned }) => ({ id, title, pinned }));
}

export async function demoApi(path: string, options?: RequestInit) {
  const method = options?.method ?? "GET";
  const id = path.split("/")[2];
  if (path === "/login") return { created: true, signed_in: true };
  if (path === "/connections") return { ready: true, connected: { calendar: false, gmail: false } };
  if (path === "/searches-left") return { ready: true, problem: "This demo shows sample results." };
  if (path.startsWith("/connections/")) throw new Error("The public demo doesn't connect to Google accounts.");
  if (path === "/conversations") return listChats();
  if (method === "DELETE") chats = chats.filter((chat) => chat.id !== id);
  else if (method === "PATCH") {
    const changes = JSON.parse(String(options?.body));
    chats = chats.map((chat) => (chat.id === id ? { ...chat, ...changes } : chat));
  } else return chats.find((chat) => chat.id === id)?.messages ?? [];
  return null;
}

function pause(time: number, signal: AbortSignal) {
  return new Promise<void>((resolve, reject) => {
    signal.throwIfAborted();
    const timer = setTimeout(resolve, time);
    signal.addEventListener("abort", () => {
      clearTimeout(timer);
      reject(signal.reason);
    });
  });
}

export async function demoStream(
  message: string,
  conversationId: string | null,
  signal: AbortSignal,
  onEvent: (event: StreamEvent, seconds: number) => void,
) {
  const started = performance.now();
  const send = (event: StreamEvent) => onEvent(event, (performance.now() - started) / 1000);
  const sample = samples.find(({ question }) => question === message) ?? samples.find(({ words }) => words.test(message));

  await pause(400, signal);
  if (sample) {
    for (const word of sample.thought.split(/(?<= )/)) {
      send({ type: "thinking", text: word });
      await pause(45, signal);
    }
    send({ type: "tool", id: "1", name: sample.tool, arguments: sample.arguments });
    await pause(1100, signal);
    send({ type: "tool_done", id: "1", ok: true, cards: sample.cards });
    await pause(400, signal);
  }
  const reply = sample?.reply ?? FALLBACK;
  for (const word of reply.split(/(?<=\s)/)) {
    send({ type: "text", text: word });
    await pause(28, signal);
  }

  const id = conversationId ?? `demo-${++count}`;
  const tools = sample ? [sample.tool] : [];
  const saved = chats.find((chat) => chat.id === id);
  const messages: Message[] = [
    ...(saved?.messages ?? []),
    { role: "user", text: message, tools: [] },
    { role: "assistant", text: reply, tools, cards: sample?.cards },
  ];
  const chat = { id, title: saved?.title ?? message.slice(0, 50), pinned: saved?.pinned ?? false, messages, updated: Date.now() };
  chats = [chat, ...chats.filter((other) => other.id !== id)];
  const done = { type: "done" as const, conversation_id: id, reply, tools_used: tools };
  send(done);
  return done;
}
