"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/formatting";
import { GROUPS, NAV } from "@/lib/nav";
import { Icon, LogoMark } from "@/components/ui/Icon";
import type { Health } from "@/lib/types";

export function Sidebar({ onNavigate, health }: { onNavigate?: () => void; health: Health | null }) {
  const path = usePathname();
  return (
    <nav aria-label="Primary" className="flex h-full flex-col">
      <Link href="/" onClick={onNavigate} className="flex items-center gap-2.5 px-5 pb-5 pt-6" aria-label="AI Smell Lab home">
        <LogoMark />
        <span className="leading-tight"><span className="block text-[15px] font-semibold tracking-tight">AI Smell Lab</span><span className="eyebrow !text-[10px]">research workspace</span></span>
      </Link>
      <div className="flex-1 overflow-y-auto px-3 pb-4">
        {GROUPS.map((g) => (
          <div key={g} className="mb-4">
            <p className="eyebrow mb-1.5 px-2 !text-[10px] !text-ink3">{g}</p>
            <ul className="space-y-px">
              {NAV.filter((n) => n.group === g).map((n) => {
                const active = n.href === "/" ? path === "/" : path.startsWith(n.href);
                return (
                  <li key={n.href}>
                    <Link href={n.href} onClick={onNavigate} aria-current={active ? "page" : undefined} data-testid={`nav-${n.href === "/" ? "home" : n.href.slice(1)}`}
                      className={cn("relative flex items-center gap-2.5 rounded-md px-2.5 py-[7px] text-[13.5px] transition-colors",
                        active ? "bg-surface2 font-medium text-ink" : "text-ink2 hover:bg-surface2/70 hover:text-ink")}>
                      {active && <span aria-hidden="true" className="absolute inset-y-1.5 left-0 w-[2.5px] rounded-full bg-accent" />}
                      <Icon name={n.icon} size={16} className={active ? "text-accent" : undefined} />
                      {n.label}
                    </Link>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </div>
      <div className="border-t border-rule px-5 py-3.5 text-[12px] leading-relaxed text-ink2">
        <p className="font-mono">{health ? `model v${health.model_version} · api v${health.api_version}` : "backend not connected"}</p>
        <p>CPU-only · offline inference</p>
      </div>
    </nav>
  );
}
