"use client";
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { THEME_STORAGE_KEY } from "@/lib/theme-script";

export type ThemePreference = "light" | "dark" | "system";
interface ThemeCtx { preference: ThemePreference; resolved: "light" | "dark"; setPreference: (p: ThemePreference) => void }
const Ctx = createContext<ThemeCtx | null>(null);

const systemDark = (): boolean => typeof window !== "undefined" && window.matchMedia("(prefers-color-scheme: dark)").matches;
const resolve = (p: ThemePreference): "light" | "dark" => (p === "dark" || (p === "system" && systemDark()) ? "dark" : "light");

function readStored(): ThemePreference {
  try {
    const v = localStorage.getItem(THEME_STORAGE_KEY);
    return v === "dark" || v === "system" || v === "light" ? v : "light";   // new users: light
  } catch { return "light"; }
}

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [preference, setPref] = useState<ThemePreference>("light");
  const [resolved, setResolved] = useState<"light" | "dark">("light");
  const [ready, setReady] = useState(false);              // until the stored preference is read, never touch the DOM theme

  useEffect(() => {                                      // sync React state with what the inline script already applied
    const p = readStored();
    setPref(p);
    setResolved(resolve(p));
    setReady(true);
  }, []);

  useEffect(() => {
    if (!ready) return;                                  // otherwise the default "light" would overwrite the saved theme for one frame
    const apply = () => {
      const r = resolve(preference);
      setResolved(r);
      document.documentElement.dataset.theme = r;
      document.documentElement.style.colorScheme = r;
    };
    apply();
    if (preference !== "system") return;
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    mq.addEventListener("change", apply);
    return () => mq.removeEventListener("change", apply);
  }, [preference, ready]);

  const setPreference = useCallback((p: ThemePreference) => {
    setPref(p);
    try { localStorage.setItem(THEME_STORAGE_KEY, p); } catch { /* storage unavailable: theme still applies for this session */ }
  }, []);

  const value = useMemo(() => ({ preference, resolved, setPreference }), [preference, resolved, setPreference]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useTheme(): ThemeCtx {
  const c = useContext(Ctx);
  if (!c) throw new Error("useTheme must be used inside ThemeProvider");
  return c;
}
