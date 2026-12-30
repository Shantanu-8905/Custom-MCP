"use client";

import { useEffect, useState, type RefObject } from "react";
import { callApi } from "./api";

export type Connected = { calendar: boolean; gmail: boolean };
type Service = keyof Connected;

const services: { id: Service; name: string; about: string }[] = [
  { id: "calendar", name: "Google Calendar", about: "Read your events. It can't add, change or delete them." },
  {
    id: "gmail",
    name: "Gmail",
    about: "Find emails and read the sender, subject and a short preview. It can't send or delete.",
  },
];

const builtIn = [
  { name: "Web search and movie reviews", about: "Tavily" },
  { name: "Places and travel times", about: "OpenStreetMap" },
  { name: "Links for food and cabs", about: "Swiggy, Zomato, Uber" },
  { name: "Dates and time", about: "On this computer" },
];

type Searches = { ready: boolean; left?: number | null; problem?: string };

function describe({ ready, left, problem }: Searches) {
  if (problem) return problem;
  if (!ready) return "Links and web search only. Add SERPAPI_API_KEY to .env for live results.";
  if (left == null) return "Could not check SerpApi. Links and web search are used for now.";
  return `Live results from SerpApi. ${left} searches left this month.`;
}

const message = (problem: unknown) => (problem instanceof Error ? problem.message : "Something went wrong");

export function ConnectionsDialog({
  dialog,
  connected,
  onConnected,
}: {
  dialog: RefObject<HTMLDialogElement | null>;
  connected: Connected;
  onConnected: (connected: Connected) => void;
}) {
  const [ready, setReady] = useState(true);
  const [busy, setBusy] = useState<Service | null>(null);
  const [notice, setNotice] = useState("");
  const [problem, setProblem] = useState("");
  const [searches, setSearches] = useState<Searches | null>(null);

  useEffect(() => {
    callApi("/connections")
      .then((status) => {
        setReady(status.ready);
        onConnected(status.connected);
        const result = new URLSearchParams(location.search);
        const added = services.find((service) => service.id === result.get("connected"));
        const failed = result.get("problem");
        if (!added && !failed) return;
        if (added) setNotice(`${added.name} is connected.`);
        if (failed) setProblem(failed);
        history.replaceState(null, "", "/");
        dialog.current?.showModal();
      })
      .catch(() => undefined);
  }, [dialog, onConnected]);

  async function connect(service: Service) {
    setBusy(service);
    setNotice("");
    setProblem("");
    try {
      const { url } = await callApi(`/connections/${service}`, { method: "POST" });
      location.assign(url);
    } catch (reason) {
      setProblem(message(reason));
      setBusy(null);
    }
  }

  async function disconnect(service: Service, name: string) {
    setBusy(service);
    setNotice("");
    setProblem("");
    try {
      await callApi(`/connections/${service}`, { method: "DELETE" });
      onConnected((await callApi("/connections")).connected);
      setNotice(`${name} is disconnected.`);
    } catch (reason) {
      setProblem(message(reason));
    } finally {
      setBusy(null);
    }
  }

  return (
    <dialog
      ref={dialog}
      onToggle={(event) => {
        if (event.newState !== "open") return;
        callApi("/searches-left")
          .then(setSearches)
          .catch(() => setSearches({ ready: true }));
      }}
      aria-labelledby="connections-title"
      className="glass glass-solid fixed! m-auto w-[min(32rem,calc(100vw-2rem))] rounded-3xl p-6 text-foreground backdrop:bg-black/40 backdrop:backdrop-blur-sm"
    >
      <h2 id="connections-title" className="text-xl font-semibold">
        Connections
      </h2>
      <p className="mt-1 text-muted">Choose what your assistant can read.</p>

      {notice && (
        <p role="status" className="mt-4 text-accent-text">
          {notice}
        </p>
      )}
      {problem && (
        <p role="alert" className="mt-4 text-danger">
          {problem}
        </p>
      )}
      {!ready && (
        <p className="mt-4 rounded-2xl bg-panel px-4 py-3">
          Google isn&apos;t set up yet. Add credentials.json to the project folder, then reload this page.
        </p>
      )}

      <ul className="mt-4 border-y border-line">
        {services.map((service) => (
          <li key={service.id} className="flex items-center gap-4 border-b border-line py-4 last:border-b-0">
            <div className="min-w-0 flex-1">
              <p className="font-medium">{service.name}</p>
              <p className="text-sm text-muted">{service.about}</p>
            </div>
            {connected[service.id] ? (
              <button
                onClick={() => disconnect(service.id, service.name)}
                disabled={busy !== null}
                aria-label={`Disconnect ${service.name}`}
                className="shrink-0 rounded-full border border-line px-4 py-1.5 hover:bg-panel disabled:opacity-60"
              >
                Disconnect
              </button>
            ) : (
              <button
                onClick={() => connect(service.id)}
                disabled={busy !== null || !ready}
                aria-label={`Connect ${service.name}`}
                className="glass-accent shrink-0 rounded-full px-5 py-1.5 font-medium text-white disabled:opacity-60"
              >
                {busy === service.id ? "Opening Google" : "Connect"}
              </button>
            )}
          </li>
        ))}
      </ul>

      <h3 className="mt-5 font-medium">Flights, shopping, places and videos</h3>
      <p className="mt-1 text-sm text-muted">{searches ? describe(searches) : "Checking"}</p>

      <h3 className="mt-5 font-medium">Always on</h3>
      <ul className="mt-1 text-sm text-muted">
        {builtIn.map((tool) => (
          <li key={tool.name}>
            {tool.name} ({tool.about})
          </li>
        ))}
      </ul>

      <p className="mt-5 text-sm text-muted">
        When you ask about your calendar or email, the matching details are sent to Groq to write the answer, and the
        answer is saved in your chats.
      </p>
      <form method="dialog" className="mt-5 flex justify-end">
        <button className="glass-accent rounded-full px-5 py-2 font-medium text-white">Done</button>
      </form>
    </dialog>
  );
}
