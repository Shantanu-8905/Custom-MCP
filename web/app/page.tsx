"use client";

import { useCallback, useEffect, useState } from "react";
import { callApi, SIGNED_OUT } from "./api";
import { Chat } from "./chat";
import { LoginForm } from "./login-form";
import { Space } from "./space";
import { useSettings } from "./use-settings";

type Login = { created: boolean; signed_in: boolean };

export default function Home() {
  const { settings } = useSettings();
  const [login, setLogin] = useState<Login | null>(null);
  const [problem, setProblem] = useState("");

  const check = useCallback(() => {
    return callApi("/login")
      .then((status) => {
        setProblem("");
        setLogin(status);
      })
      .catch((reason: Error) => setProblem(reason.message));
  }, []);

  useEffect(() => {
    check();
    addEventListener(SIGNED_OUT, check);
    return () => removeEventListener(SIGNED_OUT, check);
  }, [check]);

  if (login?.signed_in) return <Chat onSignOut={check} />;

  return (
    <main className="grid min-h-dvh place-items-center p-4">
      <Space thinking={false} moving={settings.background === "moving"} />
      {problem ? (
        <div role="alert" className="glass rounded-3xl p-6">
          <p>{problem}</p>
          <button onClick={check} className="glass-accent mt-4 rounded-full px-5 py-2 font-medium text-white">
            Try again
          </button>
        </div>
      ) : (
        login && <LoginForm key={String(login.created)} create={!login.created} onSignedIn={check} />
      )}
    </main>
  );
}
