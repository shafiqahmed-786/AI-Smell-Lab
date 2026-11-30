import { cn, pct } from "@/lib/formatting";

export const PALETTE = ["var(--c1)", "var(--c2)", "var(--c3)", "var(--c4)", "var(--c5)", "var(--c6)"];
export const colorAt = (i: number): string => PALETTE[i % PALETTE.length] ?? "var(--c1)";

/** One segmented bar showing normalised mixture composition. */
export function CompositionBar({ parts, className }: { parts: Array<{ name: string; value: number }>; className?: string }) {
  const total = parts.reduce((s, p) => s + Math.max(p.value, 0), 0) || 1;
  return (
    <figure className={cn("space-y-2", className)} aria-label="Mixture composition (normalised model weights)">
      <div className="flex h-5 w-full overflow-hidden rounded-[3px] bg-surface2" data-testid="composition-bar">
        {parts.map((p, i) => <div key={i} title={`${p.name}: ${pct(p.value / total)}`} className="h-full border-r border-surface transition-[width] duration-500 last:border-0" style={{ width: `${(Math.max(p.value, 0) / total) * 100}%`, background: colorAt(i) }} />)}
      </div>
      <figcaption className="flex flex-wrap gap-x-4 gap-y-1 text-[12.5px]">
        {parts.map((p, i) => <span key={i} className="inline-flex items-center gap-1.5"><span className="inline-block h-2.5 w-2.5 rounded-[2px]" style={{ background: colorAt(i) }} /><span>{p.name}</span><span className="num font-mono text-ink2">{pct(p.value / total, 0)}</span></span>)}
      </figcaption>
    </figure>
  );
}
