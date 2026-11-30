import type { ReactNode } from "react";
import { cn } from "@/lib/formatting";

export function PageHeader({ eyebrow, title, description, actions }: { eyebrow?: string; title: string; description?: ReactNode; actions?: ReactNode }) {
  return (
    <header className="mb-8 flex flex-wrap items-end justify-between gap-x-8 gap-y-4 border-b border-rule pb-6">
      <div className="min-w-0 max-w-3xl">
        {eyebrow && <p className="eyebrow mb-2">{eyebrow}</p>}
        <h1 className="display text-[30px] font-medium leading-tight text-ink sm:text-[34px]">{title}</h1>
        {description && <p className="measure mt-2.5 text-[15px] text-ink2">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </header>
  );
}

export function Section({ title, aside, children, className, id }: { title?: ReactNode; aside?: ReactNode; children: ReactNode; className?: string; id?: string }) {
  return (
    <section id={id} className={cn("min-w-0", className)}>
      {(title || aside) && (
        <div className="mb-3 flex items-baseline justify-between gap-4 border-t border-rule2 pt-3">
          {title && <h2 className="eyebrow !text-ink">{title}</h2>}
          {aside && <div className="text-[13px] text-ink2">{aside}</div>}
        </div>
      )}
      {children}
    </section>
  );
}

export function Stat({ label, value, sub, className, size = "md" }: { label: string; value: ReactNode; sub?: ReactNode; className?: string; size?: "md" | "lg" }) {
  return (
    <div className={cn("min-w-0", className)}>
      <p className="eyebrow">{label}</p>
      <p className={cn("num mt-1 font-medium leading-none tracking-tight", size === "lg" ? "display text-[40px]" : "text-2xl")}>{value}</p>
      {sub && <p className="mt-1.5 text-[13px] text-ink2">{sub}</p>}
    </div>
  );
}

export function DL({ items, className }: { items: Array<[ReactNode, ReactNode]>; className?: string }) {
  return (
    <dl className={cn("divide-y divide-rule text-sm", className)}>
      {items.map(([k, v], i) => (
        <div key={i} className="flex items-baseline justify-between gap-6 py-2">
          <dt className="text-ink2">{k}</dt>
          <dd className="num min-w-0 break-words text-right font-medium [overflow-wrap:anywhere]">{v}</dd>
        </div>
      ))}
    </dl>
  );
}

export function Caveat({ children }: { children: ReactNode }) {
  return <p className="measure text-[13px] italic text-ink2">{children}</p>;
}
