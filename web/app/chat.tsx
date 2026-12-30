"use client";

import { useCallback, useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { callApi, streamChat, type StreamEvent } from "./api";
import { ConnectionsDialog, type Connected } from "./connections-dialog";
import { ChatRow, type SavedChat } from "./chat-row";
import { isDemo, repository, samples } from "./demo";
import { Orb } from "./orb";
import { Reply, type Message } from "./reply";
import { defaultSettings } from "./settings";
import { SettingsDialog } from "./settings-dialog";
import { Space } from "./space";
import { useSettings } from "./use-settings";


const googleExamples = [
  { topic: "Calendar", service: "calendar", question: "What is on my calendar tomorrow?" },
  { topic: "Email", service: "gmail", question: "Do I have any unread emails from today?" },
] as const;

const examples = [
  { topic: "Nearby", question: "Find petrol pumps in Baner, Pune" },
  { topic: "Food", question: "I want to order biryani" },
  { topic: "Videos", question: "Show me videos to learn FastAPI" },
  { topic: "Shopping", question: "Find Levi's black t-shirts under ₹1,500" },
  { topic: "Flights", question: "Find flights from Pune to Delhi next Friday" },
  { topic: "Cinema", question: "Which movies are showing in Pune?" },
];

function addEvent(reply: Message, event: StreamEvent): Message {
  const steps = reply.steps ?? [];
  switch (event.type) {
    case "thinking":
      return { ...reply, thoughts: (reply.thoughts ?? "") + event.text };
    case "tool":
      return {
        ...reply,
        text: "",
        thoughts: "",
        steps: [...steps, { id: event.id, name: event.name, arguments: event.arguments, state: "working" }],
      };
    case "tool_done":
      return {
        ...reply,
        cards: [...(reply.cards ?? []), ...(event.cards ?? [])],
        steps: steps.map((step) => (step.id === event.id ? { ...step, state: event.ok ? "done" : "failed" } : step)),
      };
    case "text":
      return { ...reply, text: reply.text + event.text };
    case "done":
      return { ...reply, text: event.reply, tools: event.tools_used, live: false };
    default:
      return reply;
  }
}

export function Chat({ onSignOut }: { onSignOut: () => void }) {
  const { settings, change } = useSettings();
  const [chats, setChats] = useState<SavedChat[]>([]);
  const [chatId, setChatId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [filter, setFilter] = useState("");
  const [menuOpen, setMenuOpen] = useState(false);
  const [copied, setCopied] = useState<number | null>(null);
  const [loading, setLoading] = useState(false);
  const [thinking, setThinking] = useState(false);
  const [atBottom, setAtBottom] = useState(true);
  const [error, setError] = useState("");
  const [connected, setConnected] = useState<Connected>({ calendar: false, gmail: false });
  const scroller = useRef<HTMLDivElement>(null);
  const content = useRef<HTMLDivElement>(null);
  const follow = useRef(false);
  const stopper = useRef<AbortController | null>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const connections = useRef<HTMLDialogElement>(null);
  const box = useRef<HTMLTextAreaElement>(null);

  const name = settings.name.trim() || defaultSettings.name;
  const busy = loading || thinking;
  const suggestions = isDemo ? samples : [...googleExamples.filter((example) => connected[example.service]), ...examples].slice(0, 6);
  const sidebarShown = settings.sidebar === "shown";
  const visibleChats = chats.filter((chat) => chat.title.toLowerCase().includes(filter.trim().toLowerCase()));

  const toggleSidebar = useCallback(() => {
    if (matchMedia("(min-width: 48rem)").matches) change({ sidebar: sidebarShown ? "hidden" : "shown" });
    else setMenuOpen((open) => !open);
  }, [change, sidebarShown]);

  useEffect(() => {
    callApi("/conversations")
      .then(setChats)
      .catch((problem: Error) => setError(problem.message));
  }, []);

  useEffect(() => {
    if (!content.current) return;
    const growth = new ResizeObserver(() => {
      if (follow.current) scroller.current?.scrollTo({ top: scroller.current.scrollHeight });
    });
    growth.observe(content.current);
    return () => growth.disconnect();
  }, []);

  useEffect(() => {
    function shortcut(event: globalThis.KeyboardEvent) {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "b") {
        event.preventDefault();
        toggleSidebar();
      }
    }
    addEventListener("keydown", shortcut);
    return () => removeEventListener("keydown", shortcut);
  }, [toggleSidebar]);

  function watchScroll() {
    const area = scroller.current;
    if (!area) return;
    follow.current = area.scrollHeight - area.scrollTop - area.clientHeight < 60;
    setAtBottom(follow.current);
  }

  function goToLatest() {
    follow.current = true;
    scroller.current?.scrollTo({ top: scroller.current.scrollHeight, behavior: "smooth" });
  }

  async function run(action: () => Promise<void>) {
    setError("");
    setLoading(true);
    try {
      await action();
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : "Something went wrong");
    } finally {
      setLoading(false);
    }
  }

  function signOut() {
    run(async () => {
      await callApi("/logout", { method: "POST" });
      onSignOut();
    });
  }

  function newChat() {
    follow.current = false;
    setChatId(null);
    setMessages([]);
    setError("");
    setMenuOpen(false);
    box.current?.focus();
  }

  function openChat(id: string) {
    setMenuOpen(false);
    follow.current = true;
    run(async () => {
      setMessages(await callApi(`/conversations/${id}`));
      setChatId(id);
    });
  }

  function deleteChat(chat: SavedChat) {
    if (!window.confirm(`Delete "${chat.title}"? This can't be undone.`)) return;
    run(async () => {
      await callApi(`/conversations/${chat.id}`, { method: "DELETE" });
      setChats(await callApi("/conversations"));
      if (chat.id === chatId) newChat();
    });
  }

  function changeChat(chat: SavedChat, changes: { title?: string; pinned?: boolean }) {
    run(async () => {
      await callApi(`/conversations/${chat.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(changes),
      });
      setChats(await callApi("/conversations"));
    });
  }

  async function send(question: string) {
    const text = question.trim();
    if (!text || busy) return;

    const before = messages;
    const controller = new AbortController();
    stopper.current = controller;
    follow.current = true;
    setError("");
    setInput("");
    setThinking(true);
    setMessages([
      ...before,
      { role: "user", text, tools: [] },
      { role: "assistant", text: "", tools: [], steps: [], live: true },
    ]);

    try {
      const result = await streamChat(text, chatId, settings.area, controller.signal, (event, seconds) => {
        setMessages((current) => [...current.slice(0, -1), { ...addEvent(current[current.length - 1], event), seconds }]);
      });
      setChatId(result.conversation_id);
      setChats(await callApi("/conversations"));
    } catch (problem) {
      setMessages(before);
      setInput(text);
      if (!controller.signal.aborted) setError(problem instanceof Error ? problem.message : "Something went wrong");
    } finally {
      setThinking(false);
      box.current?.focus();
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (thinking) stopper.current?.abort();
    else send(input);
  }

  function handleKey(event: KeyboardEvent) {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      if (!busy) send(input);
    }
  }

  async function copy(text: string, index: number) {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(index);
      setTimeout(() => setCopied(null), 2000);
    } catch {
      setError("Your browser did not allow copying. Select the text and copy it instead.");
    }
  }

  function download() {
    const text = messages.map((message) => `${message.role === "user" ? "You" : name}:\n${message.text}`).join("\n\n");
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
    link.download = "chat.txt";
    link.click();
    URL.revokeObjectURL(link.href);
  }

  return (
    <div className="opening flex h-dvh gap-4 overflow-hidden p-3 md:p-4">
      <Space thinking={thinking} moving={settings.background === "moving"} />
      {menuOpen && (
        <button aria-label="Close chats" onClick={() => setMenuOpen(false)} className="fixed inset-0 z-10 bg-black/40 md:hidden" />
      )}
      <nav
        aria-label="Saved chats"
        inert={!sidebarShown && !menuOpen}
        className={`${menuOpen ? "flex" : "hidden"} sidebar glass fixed! inset-y-3 left-3 z-20 w-72 shrink-0 flex-col gap-3 rounded-3xl p-4 md:static! md:flex`}
      >
        <button
          onClick={newChat}
          disabled={busy}
          className="glass-accent rounded-2xl px-4 py-2.5 text-left font-medium text-white disabled:opacity-60"
        >
          New chat
        </button>
        {chats.length > 0 && (
          <input
            type="search"
            value={filter}
            onChange={(event) => setFilter(event.target.value)}
            placeholder="Search chats"
            aria-label="Search chats"
            className="rounded-2xl border border-line bg-panel px-4 py-2"
          />
        )}
        <ul className="flex min-h-0 flex-1 flex-col gap-0.5 overflow-y-auto">
          {visibleChats.map((chat) => (
            <ChatRow
              key={chat.id}
              chat={chat}
              current={chat.id === chatId}
              busy={busy}
              onOpen={() => openChat(chat.id)}
              onChange={(changes) => changeChat(chat, changes)}
              onDelete={() => deleteChat(chat)}
            />
          ))}
          {chats.length > 0 && visibleChats.length === 0 && (
            <li className="px-3 py-2 text-muted">No chats match that search.</li>
          )}
        </ul>
        <button
          onClick={() => connections.current?.showModal()}
          className="rounded-2xl border border-line px-4 py-2 text-left hover:bg-panel"
        >
          Connections
        </button>
        <button
          onClick={() => dialog.current?.showModal()}
          className="rounded-2xl border border-line px-4 py-2 text-left hover:bg-panel"
        >
          Customize
        </button>
        {!isDemo && (
          <button
            onClick={signOut}
            disabled={busy}
            className="rounded-2xl border border-line px-4 py-2 text-left hover:bg-panel disabled:opacity-60"
          >
            Sign out
          </button>
        )}
      </nav>

      <main className="relative flex min-w-0 flex-1 flex-col gap-3">
        <header className="glass flex items-center gap-3 rounded-3xl py-2.5 pr-5 pl-3">
          <button
            onClick={toggleSidebar}
            aria-label={sidebarShown ? "Hide or show chats" : "Show chats"}
            title="Hide or show chats (Ctrl+B)"
            className="rounded-2xl p-2 hover:bg-panel"
          >
            <svg viewBox="0 0 20 20" className="size-5" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden>
              <rect x="2.5" y="3.5" width="15" height="13" rx="3" />
              <path d="M8 3.5v13" />
            </svg>
          </button>
          <h1 className="min-w-0 flex-1 truncate text-lg font-semibold">{name}</h1>
          {messages.length > 0 && !thinking && (
            <button onClick={download} className="text-sm text-muted hover:text-foreground">
              Download chat
            </button>
          )}
        </header>
        {isDemo && (
          <p className="px-5 text-sm text-muted">
            Public demo with sample answers.{" "}
            <a href={repository} target="_blank" rel="noopener noreferrer" className="text-accent-text underline">
              See the code
            </a>
          </p>
        )}

        <div ref={scroller} onScroll={watchScroll} className="flex-1 overflow-y-auto rounded-3xl px-1 md:px-4">
          <div ref={content} className="mx-auto flex min-h-full max-w-3xl flex-col gap-5 py-4">
            {messages.length === 0 && !loading && (
              <section className="my-auto">
                <Orb thinking={false} className="mb-6 size-20 text-[2.2rem]" />
                <h2 className="mb-6 text-3xl font-semibold tracking-tight text-balance">What do you want to find out?</h2>
                <ul className="glass overflow-hidden rounded-3xl">
                  {suggestions.map((example) => (
                    <li key={example.topic} className="border-b border-line last:border-b-0">
                      <button
                        onClick={() => send(example.question)}
                        className="flex w-full gap-4 px-5 py-4 text-left transition-[background,padding] duration-200 hover:bg-panel hover:pl-7"
                      >
                        <span className="w-18 shrink-0 font-medium text-accent-text">{example.topic}</span>
                        <span>{example.question}</span>
                      </button>
                    </li>
                  ))}
                </ul>
              </section>
            )}

            {messages.map((message, index) =>
              message.role === "user" ? (
                <p
                  key={index}
                  className="question glass-accent max-w-[85%] self-end rounded-3xl rounded-br-md px-5 py-2.5 whitespace-pre-wrap text-white wrap-anywhere"
                >
                  {message.text}
                </p>
              ) : (
                <Reply
                  key={index}
                  message={message}
                  copied={copied === index}
                  onCopy={() => copy(message.text, index)}
                />
              ),
            )}

            {error && (
              <p role="alert" className="glass self-start rounded-3xl px-5 py-3 text-danger">
                {error}
              </p>
            )}
          </div>
        </div>

        {!atBottom && messages.length > 0 && (
          <button
            onClick={goToLatest}
            className="glass glass-solid absolute! bottom-20 left-1/2 -translate-x-1/2 rounded-full px-4 py-1.5 text-sm"
          >
            Go to latest
          </button>
        )}

        <form onSubmit={submit} className="md:px-4">
          <div
            data-thinking={thinking}
            className="composer glass mx-auto flex max-w-3xl items-end gap-2 rounded-[1.75rem] p-2 focus-within:border-accent-text"
          >
            <textarea
              ref={box}
              value={input}
              onChange={(event) => setInput(event.target.value)}
              onKeyDown={handleKey}
              placeholder={`Message ${name}`}
              aria-label="Your message"
              maxLength={4000}
              rows={1}
              className="field-sizing-content max-h-40 min-w-0 flex-1 resize-none bg-transparent px-3 py-2 outline-none"
            />
            <button
              type="submit"
              disabled={!thinking && (loading || !input.trim())}
              className="glass-accent rounded-full px-5 py-2 font-medium text-white transition-transform active:scale-95 disabled:opacity-60"
            >
              {thinking ? "Stop" : "Send"}
            </button>
          </div>
        </form>
      </main>

      <ConnectionsDialog dialog={connections} connected={connected} onConnected={setConnected} />
      <SettingsDialog ref={dialog} settings={settings} onChange={change} />
    </div>
  );
}
