"use client";

import { useRef, useState, type FormEvent } from "react";
import { callApi } from "./api";
import { Orb } from "./orb";

type Progress = "ready" | "working" | "failed";

const FINISH_TIME = 280;
const SLOW_AFTER = 4000;
const GIVE_UP_AFTER = 30000;
const field = "mt-1.5 w-full rounded-2xl border border-line bg-panel px-4 py-2.5";

function fill(button: HTMLElement | null, percent: number) {
  button?.style.setProperty("--filled", String(Math.round(percent)));
}

function creep(button: HTMLElement | null) {
  let percent = 0;
  let timer = 0;
  function step() {
    percent += (90 - percent) * (0.05 + Math.random() * 0.25);
    fill(button, percent);
    timer = window.setTimeout(step, 80 + Math.random() * 350);
  }
  step();
  return () => clearTimeout(timer);
}

function explain(reason: unknown) {
  if (reason instanceof DOMException) return "This is taking too long. Check your connection, then try again.";
  if (reason instanceof TypeError) return "Could not reach the app. Check your connection, then try again.";
  return reason instanceof Error ? reason.message : "Something went wrong";
}

export function LoginForm({ create, onSignedIn }: { create: boolean; onSignedIn: () => Promise<void> }) {
  const [show, setShow] = useState(false);
  const [progress, setProgress] = useState<Progress>("ready");
  const [slow, setSlow] = useState(false);
  const button = useRef<HTMLButtonElement>(null);
  const passwordField = useRef<HTMLInputElement>(null);
  const [problem, setProblem] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (progress === "working") return;
    const details = new FormData(event.currentTarget);
    const password = details.get("password");
    if (create && password !== details.get("repeat")) {
      setProblem("The two passwords are different.");
      return;
    }
    setProgress("working");
    setProblem("");
    setSlow(false);
    const stopCreeping = creep(button.current);
    const slowTimer = setTimeout(() => setSlow(true), SLOW_AFTER);
    try {
      await callApi(create ? "/login/create" : "/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username: details.get("username"), password }),
        signal: AbortSignal.timeout(GIVE_UP_AFTER),
      });
      stopCreeping();
      fill(button.current, 95);
      await new Promise((resolve) => setTimeout(resolve, FINISH_TIME));
      await onSignedIn();
      setProblem("The app could not open. Allow cookies for this page, then try again.");
      setProgress("failed");
    } catch (reason) {
      fill(button.current, 0);
      setProblem(explain(reason));
      setProgress("failed");
      passwordField.current?.select();
    } finally {
      stopCreeping();
      clearTimeout(slowTimer);
    }
  }

  return (
    <form
      onSubmit={submit}
      onInput={() => progress === "failed" && setProgress("ready")}
      className="glass w-full max-w-sm rounded-3xl p-7"
    >
      <Orb thinking={progress === "working"} className="mb-5 size-14 text-[1.5rem]" />
      <h1 className="text-2xl font-semibold tracking-tight">{create ? "Create your login" : "Sign in"}</h1>
      <p className="mt-1 text-muted">
        {create ? "Only one login can exist, and it will be yours." : "Your chats, email and calendar are private."}
      </p>

      <label className="mt-6 block font-medium">
        Username
        <input name="username" autoComplete="username" autoCapitalize="none" maxLength={50} required autoFocus className={field} />
      </label>
      <label className="mt-4 block font-medium">
        Password
        <input
          ref={passwordField}
          name="password"
          type={show ? "text" : "password"}
          autoComplete={create ? "new-password" : "current-password"}
          minLength={create ? 12 : undefined}
          maxLength={200}
          required
          aria-describedby={create ? "password-help" : undefined}
          className={field}
        />
      </label>
      {create && (
        <>
          <p id="password-help" className="mt-1.5 text-sm text-muted">
            At least 12 characters. Don&apos;t reuse your Google password.
          </p>
          <label className="mt-4 block font-medium">
            Repeat password
            <input
              name="repeat"
              type={show ? "text" : "password"}
              autoComplete="new-password"
              maxLength={200}
              required
              className={field}
            />
          </label>
        </>
      )}
      <label className="mt-4 flex w-fit items-center gap-2 text-sm">
        <input
          type="checkbox"
          checked={show}
          onChange={(event) => setShow(event.target.checked)}
          className="size-4 accent-(--accent)"
        />
        Show password
      </label>

      {problem && (
        <p role="alert" className="mt-4 text-danger">
          {problem}
        </p>
      )}
      <button
        ref={button}
        type="submit"
        data-progress={progress}
        aria-disabled={progress === "working"}
        className="progress-button glass-accent mt-6 w-full rounded-full px-5 py-2.5 font-medium text-white"
      >
        <span className="relative">
          {progress === "working" && (slow ? "Still trying" : create ? "Creating login" : "Signing in")}
          {progress === "failed" && "Try again"}
          {progress === "ready" && (create ? "Create login" : "Sign in")}
        </span>
      </button>
    </form>
  );
}
