import type { Card } from "./cards";
import { demoApi, demoStream, isDemo } from "./demo";

export type Step = { id: string; name: string; arguments: Record<string, unknown>; state: "working" | "done" | "failed" };

export type StreamEvent =
  | { type: "thinking"; text: string }
  | { type: "tool"; id: string; name: string; arguments: Record<string, unknown> }
  | { type: "tool_done"; id: string; ok: boolean; cards?: Card[] }
  | { type: "text"; text: string }
  | { type: "done"; conversation_id: string; reply: string; tools_used: string[] }
  | { type: "error"; detail: string };

export const SIGNED_OUT = "signed-out";
const NOT_RUNNING = "The backend is not responding. Is it running?";

async function checkResponse(response: Response) {
  if (response.ok) return;
  if (response.status === 401) dispatchEvent(new Event(SIGNED_OUT));
  const data = await response.json().catch(() => null);
  throw new Error(typeof data?.detail === "string" ? data.detail : NOT_RUNNING);
}

export async function callApi(path: string, options?: RequestInit) {
  if (isDemo) return demoApi(path, options);
  const response = await fetch(`/api${path}`, options);
  await checkResponse(response);
  return response.status === 204 ? null : response.json();
}

export async function streamChat(
  message: string,
  conversationId: string | null,
  area: string,
  signal: AbortSignal,
  onEvent: (event: StreamEvent, seconds: number) => void,
) {
  if (isDemo) return demoStream(message, conversationId, signal, onEvent);
  const started = performance.now();
  const response = await fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message, conversation_id: conversationId, area }),
    signal,
  });
  await checkResponse(response);
  if (!response.body) throw new Error(NOT_RUNNING);

  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let waiting = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    waiting += value;
    const lines = waiting.split("\n");
    waiting = lines.pop() ?? "";
    for (const line of lines) {
      const event: StreamEvent = JSON.parse(line);
      if (event.type === "error") throw new Error(event.detail);
      onEvent(event, (performance.now() - started) / 1000);
      if (event.type === "done") return event;
    }
  }
  throw new Error("The connection closed before the answer was finished. Try again.");
}
