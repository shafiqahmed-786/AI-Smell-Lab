"use client";
import { createContext, useCallback, useContext, useMemo, useRef, useState, type ReactNode } from "react";
import { cn } from "@/lib/formatting";
import { Icon } from "@/components/ui/Icon";

type Kind = "info" | "success" | "error";
interface Toast { id: number; kind: Kind; title: string; detail?: string }
interface ToastCtx { push: (t: { kind?: Kind; title: string; detail?: string }) => void }
const Ctx = createContext<ToastCtx | null>(null);

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const next = useRef(1);
  const push = useCallback<ToastCtx["push"]>(({ kind = "info", title, detail }) => {
    const id = next.current++;
    setToasts((t) => [...t.slice(-3), { id, kind, title, detail }]);
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), kind === "error" ? 7000 : 4000);
  }, []);
  const value = useMemo(() => ({ push }), [push]);
  return (
    <Ctx.Provider value={value}>
      {children}
      <div aria-live="polite" role="status" className="pointer-events-none fixed bottom-4 right-4 z-[60] flex w-[min(92vw,22rem)] flex-col gap-2">
        {toasts.map((t) => (
          <div key={t.id} data-testid="toast" className={cn("rise pointer-events-auto flex gap-3 rounded-md border bg-surface px-3.5 py-3 text-sm shadow-[var(--shadow)]", t.kind === "error" ? "border-coral" : "border-rule2")}>
            <Icon name={t.kind === "error" ? "alert" : "check"} size={16} className={cn("mt-0.5 shrink-0", t.kind === "error" ? "text-coral" : "text-accent")} />
            <div className="min-w-0"><p className="font-medium">{t.title}</p>{t.detail && <p className="mt-0.5 text-ink2">{t.detail}</p>}</div>
            <button type="button" aria-label="Dismiss notification" className="ml-auto text-ink2 hover:text-ink" onClick={() => setToasts((x) => x.filter((y) => y.id !== t.id))}><Icon name="x" size={14} /></button>
          </div>
        ))}
      </div>
    </Ctx.Provider>
  );
}

export function useToast(): ToastCtx {
  const c = useContext(Ctx);
  if (!c) throw new Error("useToast must be used inside ToastProvider");
  return c;
}
