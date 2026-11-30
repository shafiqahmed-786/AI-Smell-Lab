import { useSyncExternalStore } from "react";

const listeners = new Set<() => void>();
const notify = () => listeners.forEach((l) => l());
if (typeof window !== "undefined") window.addEventListener("popstate", notify);

export function navigate(href: string, replace = false): void {
  if (replace) window.history.replaceState({}, "", href); else window.history.pushState({}, "", href);
  notify();
  window.scrollTo(0, 0);
}
export function usePath(): string {
  return useSyncExternalStore((cb) => { listeners.add(cb); return () => { listeners.delete(cb); }; }, () => window.location.pathname, () => "/");
}
