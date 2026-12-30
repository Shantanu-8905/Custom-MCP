"use client";

import { useCallback, useMemo, useSyncExternalStore } from "react";
import { defaultSettings, type Settings } from "./settings";

function subscribe(update: () => void) {
  window.addEventListener("settings", update);
  window.addEventListener("storage", update);
  return () => {
    window.removeEventListener("settings", update);
    window.removeEventListener("storage", update);
  };
}

function readSaved() {
  try {
    return localStorage.getItem("settings") ?? "{}";
  } catch {
    return "{}";
  }
}

export function useSettings() {
  const saved = useSyncExternalStore(subscribe, readSaved, () => "{}");
  const settings = useMemo<Settings>(() => {
    try {
      return { ...defaultSettings, ...JSON.parse(saved) };
    } catch {
      return defaultSettings;
    }
  }, [saved]);

  const change = useCallback(
    (changes: Partial<Settings>) => {
      localStorage.setItem("settings", JSON.stringify({ ...settings, ...changes }));
      window.dispatchEvent(new Event("settings"));
    },
    [settings],
  );

  return { settings, change };
}
