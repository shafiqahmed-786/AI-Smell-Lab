"use client";
import { useEffect, useState, type ReactNode } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { titleFor } from "@/lib/nav";
import { Icon } from "@/components/ui/Icon";
import { ThemeToggle } from "@/components/theme/ThemeToggle";
import { ApiStatus, useApiHealth } from "./ApiStatus";
import { Sidebar } from "./Sidebar";

export function AppShell({ children }: { children: ReactNode }) {
  const path = usePathname();
  const [open, setOpen] = useState(false);
  const health = useApiHealth();
  const title = titleFor(path);

  useEffect(() => { document.title = path === "/" ? "AI Smell Lab" : `${title} · AI Smell Lab`; setOpen(false); }, [path, title]);
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[232px_minmax(0,1fr)]">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-3 focus:top-3 focus:z-[70] focus:rounded-md focus:bg-surface focus:px-3 focus:py-2 focus:shadow-[var(--shadow)]">Skip to content</a>
      <aside className="sticky top-0 hidden h-screen border-r border-rule bg-surface/60 lg:block" data-testid="sidebar">
        <Sidebar health={health.kind === "ok" ? health.health : null} />
      </aside>

      {open && (
        <div className="fixed inset-0 z-50 lg:hidden" role="dialog" aria-modal="true" aria-label="Navigation" data-testid="mobile-drawer">
          <button type="button" aria-label="Close navigation" className="absolute inset-0 bg-black/45" onClick={() => setOpen(false)} />
          <div className="rise absolute inset-y-0 left-0 w-[17.5rem] max-w-[86vw] border-r border-rule bg-bg shadow-[var(--shadow)]">
            <Sidebar onNavigate={() => setOpen(false)} health={health.kind === "ok" ? health.health : null} />
          </div>
        </div>
      )}

      <div className="min-w-0">
        <header className="sticky top-0 z-30 flex h-14 items-center gap-3 border-b border-rule bg-bg/85 px-4 backdrop-blur sm:px-8 lg:px-10">
          <button type="button" className="grid h-9 w-9 place-items-center rounded-md border border-rule2 text-ink2 hover:bg-surface2 lg:hidden" aria-label="Open navigation" aria-expanded={open} data-testid="menu-button" onClick={() => setOpen(true)}>
            <Icon name="menu" size={18} />
          </button>
          <nav aria-label="Breadcrumb" className="flex min-w-0 items-center gap-1.5 text-[13px] text-ink2">
            <Link href="/" className="shrink-0 hover:text-ink">AI Smell Lab</Link>
            {path !== "/" && <><Icon name="chevronRight" size={13} className="shrink-0 text-ink3" /><span className="truncate font-medium text-ink" aria-current="page">{title}</span></>}
          </nav>
          <div className="ml-auto flex items-center gap-4"><ApiStatus state={health} /><ThemeToggle /></div>
        </header>
        <main id="main" className="mx-auto w-full max-w-[1480px] px-4 py-8 sm:px-8 lg:px-10 lg:py-10">{children}</main>
      </div>
    </div>
  );
}
