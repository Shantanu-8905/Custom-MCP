export const themes = ["system", "light", "dark"] as const;
export const accents = ["teal", "blue", "plum", "forest", "slate"] as const;
export const sizes = ["small", "medium", "large"] as const;
export const backgrounds = ["moving", "still"] as const;

export type Settings = {
  name: string;
  area: string;
  theme: (typeof themes)[number];
  accent: (typeof accents)[number];
  size: (typeof sizes)[number];
  background: (typeof backgrounds)[number];
  sidebar: "shown" | "hidden";
};

export const defaultSettings: Settings = {
  name: "My Assistant",
  area: "",
  theme: "system",
  accent: "teal",
  size: "medium",
  background: "moving",
  sidebar: "shown",
};

export const accentColors: Record<Settings["accent"], string> = {
  teal: "#0f766e",
  blue: "#1f5fae",
  plum: "#8b3069",
  forest: "#3f6b22",
  slate: "#4a5b6b",
};

export const applySavedSettings = `
(function () {
  function apply() {
    var saved = {};
    try { saved = JSON.parse(localStorage.getItem("settings")) || {}; } catch (error) {}
    var dark = saved.theme === "dark" || (saved.theme !== "light" && matchMedia("(prefers-color-scheme: dark)").matches);
    var page = document.documentElement;
    page.dataset.theme = dark ? "dark" : "light";
    page.dataset.accent = saved.accent || "teal";
    page.dataset.size = saved.size || "medium";
    page.dataset.sidebar = saved.sidebar || "shown";
  }
  apply();
  addEventListener("settings", apply);
  addEventListener("storage", apply);
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", apply);
})();
`;
