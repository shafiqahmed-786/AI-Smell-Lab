"use client";
import { useEffect, useRef, type KeyboardEvent, type ReactNode } from "react";
import { cn } from "@/lib/formatting";
import { Icon } from "./Icon";

export function Dialog({ open, onClose, title, children, wide }: { open: boolean; onClose: () => void; title: string; children: ReactNode; wide?: boolean }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (open && !el.open) el.showModal();
    if (!open && el.open) el.close();
  }, [open]);
  return (
    <dialog ref={ref} aria-label={title} onClose={onClose} data-testid="dialog"
      onClick={(e) => { if (e.target === ref.current) onClose(); }}
      className={cn("m-auto max-h-[86vh] w-[min(94vw,40rem)] overflow-hidden rounded-lg border border-rule2 bg-surface p-0 text-ink shadow-[var(--shadow)]", wide && "w-[min(94vw,56rem)]")}>
      <div className="flex items-center justify-between border-b border-rule px-5 py-3">
        <h2 className="text-[15px] font-medium">{title}</h2>
        <button type="button" onClick={onClose} aria-label="Close dialog" className="rounded p-1 text-ink2 hover:bg-surface2 hover:text-ink"><Icon name="x" size={16} /></button>
      </div>
      <div className="max-h-[calc(86vh-3.5rem)] overflow-auto p-5">{children}</div>
    </dialog>
  );
}

export function Tabs<T extends string>({ label, tabs, value, onChange }: { label: string; tabs: Array<{ id: T; label: string }>; value: T; onChange: (v: T) => void }) {
  const move = (e: KeyboardEvent<HTMLButtonElement>, i: number) => {
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    const n = tabs[(i + (e.key === "ArrowRight" ? 1 : tabs.length - 1)) % tabs.length];
    if (n) { onChange(n.id); document.getElementById(`tab-${n.id}`)?.focus(); }
  };
  return (
    <div role="tablist" aria-label={label} className="scroll-x mb-6 flex gap-6 border-b border-rule">
      {tabs.map((t, i) => {
        const on = t.id === value;
        return (
          <button key={t.id} id={`tab-${t.id}`} role="tab" type="button" aria-selected={on} aria-controls={`panel-${t.id}`} tabIndex={on ? 0 : -1}
            onClick={() => onChange(t.id)} onKeyDown={(e) => move(e, i)}
            className={cn("-mb-px whitespace-nowrap border-b-2 pb-2.5 pt-1 text-sm font-medium transition-colors", on ? "border-accent text-ink" : "border-transparent text-ink2 hover:text-ink")}>
            {t.label}
          </button>
        );
      })}
    </div>
  );
}

export function TabPanel({ id, value, children }: { id: string; value: string; children: ReactNode }) {
  if (id !== value) return null;
  return <div role="tabpanel" id={`panel-${id}`} aria-labelledby={`tab-${id}`} className="rise">{children}</div>;
}
