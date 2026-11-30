"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { cn } from "@/lib/formatting";
import type { Health } from "@/lib/types";

type State = { kind: "checking" } | { kind: "ok"; health: Health } | { kind: "down" };

export function useApiHealth(): State {
  const [s, setS] = useState<State>({ kind: "checking" });
  useEffect(() => {
    let alive = true;
    const check = () => api.health().then((health) => alive && setS({ kind: "ok", health }), () => alive && setS({ kind: "down" }));
    check();
    const t = setInterval(check, 30_000);
    window.addEventListener("focus", check);
    return () => { alive = false; clearInterval(t); window.removeEventListener("focus", check); };
  }, []);
  return s;
}

export function ApiStatus({ state }: { state: State }) {
  const text = state.kind === "checking" ? "Connecting…" : state.kind === "down" ? "API offline" : state.health.status === "ok" ? "API online" : "API degraded";
  const dot = state.kind === "ok" && state.health.status === "ok" ? "bg-accent" : state.kind === "checking" ? "bg-ink3" : "bg-coral";
  return (
    <span className="inline-flex items-center gap-2 text-[12.5px] text-ink2" data-testid="api-status" role="status">
      <span className={cn("h-2 w-2 rounded-full", dot)} aria-hidden="true" />
      <span className="hidden sm:inline">{text}</span><span className="sr-only sm:hidden">{text}</span>
    </span>
  );
}
