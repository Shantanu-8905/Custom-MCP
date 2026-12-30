"use client";

import { useEffect, useState } from "react";
import type { Step } from "./api";
import { Cards, type Card } from "./cards";
import { Orb } from "./orb";

export type Message = {
  role: "user" | "assistant";
  text: string;
  tools: string[];
  cards?: Card[];
  steps?: Step[];
  thoughts?: string;
  seconds?: number;
  live?: boolean;
};

const labels: Record<string, [working: string, done: string]> = {
  get_current_time: ["Checking the time", "Checked the time"],
  days_until: ["Counting the days", "Counted the days"],
  web_search: ["Searching the web", "Searched the web"],
  find_place: ["Looking up the place", "Looked up the place"],
  travel_time: ["Measuring the route", "Measured the route"],
  get_calendar_events: ["Checking your calendar", "Checked your calendar"],
  search_flights: ["Searching for flights", "Searched for flights"],
  search_products: ["Searching the shops", "Searched the shops"],
  movies_in_cinemas: ["Finding movies in cinemas", "Found movies in cinemas"],
  movie_info: ["Looking up the movie", "Looked up the movie"],
  search_nearby: ["Looking for places", "Looked for places"],
  search_videos: ["Searching YouTube", "Searched YouTube"],
  order_food: ["Getting food links", "Got food links"],
  book_cab: ["Getting cab links", "Got cab links"],
  search_emails: ["Searching your email", "Searched your email"],
};

function label(name: string, state: Step["state"]) {
  const [working, done] = labels[name] ?? [name, name];
  return state === "working" ? working : done;
}

function TypedText({ text, animate }: { text: string; animate: boolean }) {
  const [shown, setShown] = useState(animate ? 0 : text.length);
  const visible = Math.min(shown, text.length);

  useEffect(() => {
    if (visible >= text.length) return;
    const instant = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const frame = requestAnimationFrame(() => {
      const left = text.length - visible;
      setShown(instant ? text.length : visible + Math.max(1, Math.ceil(left / 40)));
    });
    return () => cancelAnimationFrame(frame);
  }, [visible, text]);

  return (
    <p className="leading-relaxed whitespace-pre-wrap wrap-anywhere">
      {text.slice(0, visible)}
      {visible < text.length && <span className="caret" aria-hidden />}
    </p>
  );
}

function Steps({ steps }: { steps: Step[] }) {
  return (
    <ol className="flex flex-col gap-1.5">
      {steps.map((step) => (
        <li key={step.id} className="step flex items-start gap-2.5" data-state={step.state}>
          <span className="step-mark mt-1.5 shrink-0" aria-hidden />
          <span className="min-w-0">
            <span className="text-accent-text">{label(step.name, step.state)}</span>
            <span className="text-muted wrap-anywhere">
              {Object.values(step.arguments).some(Boolean) && ": "}
              {Object.values(step.arguments).filter(Boolean).join(step.name === "travel_time" ? " to " : ", ")}
              {step.state === "failed" && " (did not work, trying again)"}
            </span>
          </span>
        </li>
      ))}
    </ol>
  );
}

export function Reply({ message, onCopy, copied }: { message: Message; onCopy: () => void; copied: boolean }) {
  const steps = message.steps ?? [];
  const tools = [...new Set(message.tools)];
  const waiting = message.live && !message.text;

  return (
    <article className="flex max-w-[94%] items-start gap-3 self-start">
      <Orb thinking={Boolean(message.live)} className="mt-2 size-9 max-md:hidden" />
      <div className="answer glass flex min-w-0 flex-col gap-3 rounded-3xl rounded-tl-md px-5 py-4">
        {waiting && (
          <div role="status" className="flex items-center gap-2">
            <span className="shimmer font-medium">{steps.length ? "Working on it" : "Thinking"}</span>
            <span className="thinking" aria-hidden>
              <i />
              <i />
              <i />
              <i />
            </span>
          </div>
        )}

        {message.live && steps.length > 0 && <Steps steps={steps} />}
        {waiting && message.thoughts && (
          <p className="line-clamp-2 max-w-prose text-sm text-muted wrap-anywhere">{message.thoughts.slice(-180)}</p>
        )}

        {!message.live && steps.length > 0 && (
          <details className="text-sm">
            <summary className="cursor-pointer text-accent-text">
              {steps.length === 1 ? "1 step" : `${steps.length} steps`} in {message.seconds?.toFixed(1)} seconds
            </summary>
            <div className="mt-2">
              <Steps steps={steps} />
            </div>
          </details>
        )}
        {!message.live && steps.length === 0 && tools.length > 0 && (
          <p className="text-sm text-accent-text">{tools.map((tool) => label(tool, "done")).join(", ")}</p>
        )}

        {message.text && <TypedText text={message.text} animate={Boolean(message.live)} />}
        {message.cards && message.cards.length > 0 && <Cards cards={message.cards} />}
        {!message.live && (
          <button onClick={onCopy} className="self-start text-sm text-muted hover:text-foreground">
            {copied ? "Copied" : "Copy"}
          </button>
        )}
      </div>
    </article>
  );
}
