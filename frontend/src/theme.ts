// Two brand themes (see index.css). A per-PC display preference, like the language: not patient data.
// Saved only when staff change it, so a fresh PC stores nothing.
import { useEffect, useState } from "react";

export type Theme = "jacaranda" | "slate";
export const THEMES: Theme[] = ["jacaranda", "slate"];
const KEY = "mapokezi.theme";

const read = (): Theme => (localStorage.getItem(KEY) === "slate" ? "slate" : "jacaranda");
const apply = (t: Theme) => {
  if (t === "jacaranda") delete document.documentElement.dataset.theme;
  else document.documentElement.dataset.theme = t;
};

// Apply before React renders so the first paint is already in the right colours.
apply(read());

export function useTheme() {
  const [theme, setThemeState] = useState<Theme>(read);
  useEffect(() => {
    // Another tab (e.g. the TV board) follows a change made at the desk.
    const onStorage = (e: StorageEvent) => { if (e.key === KEY) { const t = read(); apply(t); setThemeState(t); } };
    window.addEventListener("storage", onStorage);
    return () => window.removeEventListener("storage", onStorage);
  }, []);
  const setTheme = (t: Theme) => { localStorage.setItem(KEY, t); apply(t); setThemeState(t); };
  return { theme, setTheme };
}
