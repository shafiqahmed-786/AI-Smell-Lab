"use client";
import { useMountedFrame } from "@/hooks/useMounted";
import { cn, fmt } from "@/lib/formatting";

export interface BarItem { label: string; value: number; display?: string; flag?: string; title?: string; color?: string }

/** Horizontal ranked bars: label · bar · value. Open layout (no card), animated on data change. */
export function HBarList({ items, max = 1, format = (v) => fmt(v, 3), labelWidth = "9.5rem", color = "var(--c1)", ariaLabel, className }: {
  items: BarItem[]; max?: number; format?: (v: number) => string; labelWidth?: string; color?: string; ariaLabel: string; className?: string;
}) {
  const on = useMountedFrame(items.map((i) => i.label + i.value).join("|"));
  const top = Math.max(max, 1e-9);
  return (
    <ul aria-label={ariaLabel} className={cn("space-y-1", className)}>
      {items.map((it) => (
        <li key={it.label} title={it.title} className="grid items-center gap-3 text-[13.5px]" style={{ gridTemplateColumns: `${labelWidth} minmax(0,1fr) 3.6rem` }}>
          <span className="truncate" title={it.label}>{it.label}{it.flag && <sup className="ml-0.5 text-citrus-ink" title="rare descriptor: pooled calibration, individually unverified">{it.flag}</sup>}</span>
          <span className="h-[7px] rounded-[1px] bg-surface2" aria-hidden="true">
            <span className="block h-full rounded-[1px] transition-[width] duration-700 ease-out" style={{ width: on ? `${Math.min(100, (Math.max(it.value, 0) / top) * 100)}%` : "0%", background: it.color ?? color }} />
          </span>
          <span className="num text-right font-mono text-[12.5px] text-ink2">{it.display ?? format(it.value)}</span>
        </li>
      ))}
    </ul>
  );
}

/** Eight vertical sensor-channel bars with optional ±sd whiskers; grows from zero when `animateKey` changes. */
export function ChannelBars({ values, std, saturated, roles, animateKey, height = 210, labels }: {
  values: number[]; std?: number[]; saturated?: boolean[]; roles?: string[]; animateKey?: string | number; height?: number; labels?: string[];
}) {
  const on = useMountedFrame(animateKey ?? values.join(","));
  return (
    <figure className="w-full" aria-label="Sensor channel responses (simulated)">
      <div className="flex gap-3" style={{ height }}>
        <div className="relative w-6 shrink-0 text-right font-mono text-[10.5px] text-ink3" aria-hidden="true">
          {[1, 0.5, 0].map((t) => <span key={t} className="absolute right-0 -translate-y-1/2" style={{ top: `${(1 - t) * 100}%` }}>{t}</span>)}
        </div>
        <div className="relative grid flex-1 grid-cols-8 gap-2 sm:gap-3">
          {[0, 0.5, 1].map((t) => <div key={t} aria-hidden="true" className="pointer-events-none absolute inset-x-0 border-t border-dashed border-rule" style={{ top: `${(1 - t) * 100}%` }} />)}
          {values.map((v, i) => {
            const s = std?.[i] ?? 0;
            return (
              <div key={i} className="relative flex h-full items-end justify-center" title={`${labels?.[i] ?? `ch${i + 1}`}${roles?.[i] ? ` · ${roles[i]}` : ""}: ${fmt(v, 3)}${s ? ` ± ${fmt(s, 3)}` : ""}${saturated?.[i] ? " (clipped at 1.0)" : ""}`}>
                <div className="w-full max-w-[44px] rounded-t-[2px] transition-[height] duration-[900ms] ease-out" data-testid={`channel-bar-${i + 1}`}
                  style={{ height: on ? `${Math.max(0, Math.min(1, v)) * 100}%` : "0%", background: "var(--c1)", opacity: 0.88 }} />
                {s > 0 && on && (
                  <div aria-hidden="true" className="absolute w-px bg-ink" style={{ bottom: `${Math.max(0, v - s) * 100}%`, height: `${Math.min(1, v + s) * 100 - Math.max(0, v - s) * 100}%` }} />
                )}
                {saturated?.[i] && <span aria-hidden="true" className="absolute -top-0.5 h-[3px] w-full max-w-[44px] bg-citrus" />}
              </div>
            );
          })}
        </div>
      </div>
      <div className="mt-1.5 flex gap-3">
        <div className="w-6 shrink-0" />
        <div className="grid flex-1 grid-cols-8 gap-2 sm:gap-3">
          {values.map((v, i) => (
            <div key={i} className="text-center">
              <p className="font-mono text-[11px] text-ink2">{labels?.[i] ?? `ch${i + 1}`}</p>
              <p className="num font-mono text-[11.5px] text-ink">{fmt(v, 2)}</p>
            </div>
          ))}
        </div>
      </div>
      {saturated?.some(Boolean) && <figcaption className="mt-2 text-[12px] text-ink2"><span className="mr-1 inline-block h-[3px] w-4 bg-citrus align-middle" />Marked channels are clipped at the simulator&rsquo;s upper limit of 1.0.</figcaption>}
    </figure>
  );
}
