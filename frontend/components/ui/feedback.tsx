"use client";
import type { ReactNode } from "react";
import { ApiRequestError } from "@/lib/api";
import { cn } from "@/lib/formatting";
import { Button } from "./controls";
import { Icon, type IconKey } from "./Icon";

export function Skeleton({ className }: { className?: string }) {
  return <div aria-hidden="true" className={cn("skeleton h-4 w-full", className)} />;
}

export function SkeletonBlock({ lines = 4, className }: { lines?: number; className?: string }) {
  return (
    <div className={cn("space-y-2.5", className)} role="status" aria-label="Loading">
      {Array.from({ length: lines }, (_, i) => <Skeleton key={i} className={i === lines - 1 ? "w-2/3" : "w-full"} />)}
    </div>
  );
}

export function EmptyState({ title, children, icon = "info", action }: { title: string; children?: ReactNode; icon?: IconKey; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-start gap-2 border-l-2 border-rule2 py-1 pl-4">
      <Icon name={icon} size={18} className="text-ink3" />
      <p className="font-medium">{title}</p>
      {children && <div className="max-w-prose text-sm text-ink2">{children}</div>}
      {action}
    </div>
  );
}

export function ErrorState({ error, onRetry, title = "Something went wrong" }: { error: Error; onRetry?: () => void; title?: string }) {
  const api = error instanceof ApiRequestError ? error : null;
  return (
    <div role="alert" data-testid="error-state" className="rounded-md border border-coral/50 bg-err-bg p-4">
      <div className="flex items-start gap-3">
        <Icon name="alert" size={18} className="mt-0.5 shrink-0 text-coral" />
        <div className="min-w-0 space-y-1">
          <p className="font-medium">{api?.isNetwork ? "Backend not reachable" : title}</p>
          <p className="text-sm text-ink2">{error.message}</p>
          {api && !api.isNetwork && <p className="font-mono text-xs text-ink3">{api.code}{api.requestId ? ` · request ${api.requestId}` : ""}</p>}
          {onRetry && <Button size="sm" variant="secondary" icon="refresh" onClick={onRetry} className="mt-2">Try again</Button>}
        </div>
      </div>
    </div>
  );
}

export function Notice({ kind = "info", title, children, className }: { kind?: "info" | "sim" | "warn"; title?: string; children: ReactNode; className?: string }) {
  const tone = kind === "info" ? "border-rule2 bg-surface2" : "border-citrus/60 bg-warn-bg";
  return (
    <aside className={cn("flex gap-3 rounded-md border-l-[3px] border-y border-r px-3.5 py-2.5 text-[13px] leading-relaxed", tone, kind !== "info" && "border-l-citrus", className)}>
      <Icon name={kind === "info" ? "info" : "alert"} size={16} className={cn("mt-0.5 shrink-0", kind === "info" ? "text-ink2" : "text-citrus-ink")} />
      <div className="min-w-0">{title && <p className="mb-0.5 font-medium text-ink">{title}</p>}<div className="text-ink2">{children}</div></div>
    </aside>
  );
}

export function SimulationNotice({ children }: { children?: ReactNode }) {
  return <Notice kind="sim" title="Simulation">{children ?? "Synthetic sensor data with assumed parameters. Not measured, and not a validated BME688 or electronic-nose model."}</Notice>;
}
