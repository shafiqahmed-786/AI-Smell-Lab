"use client";
import { useWidth } from "@/hooks/useWidth";
import { fmt } from "@/lib/formatting";

export interface Series { name: string; color: string; values: Array<number | null>; ci?: Array<[number, number] | null> }

const ff = "var(--font-sans)";

/** Grouped vertical bars with optional 95% interval whiskers. Axis starts at 0. */
export function GroupedBars({ categories, series, yMax, height = 270, yLabel, decimals = 3, ariaLabel }: {
  categories: string[]; series: Series[]; yMax?: number; height?: number; yLabel?: string; decimals?: number; ariaLabel: string;
}) {
  const [wrap, W] = useWidth<HTMLElement>(640);
  const H = height, L = 46, R = 8, T = 18, B = 46;
  const all = series.flatMap((s) => [...s.values, ...(s.ci ?? []).flatMap((c) => (c ? [c[1]] : []))]).filter((v): v is number => v !== null);
  const maxV = Math.max(...all, 0.01);
  const step = [0.01, 0.02, 0.05, 0.1, 0.2, 0.25, 0.5, 1].find((s) => s >= maxV / 4) ?? 1;
  const top = yMax ?? Math.ceil((maxV * 1.04) / step) * step;
  const x0 = L, x1 = W - R, yb = H - B, yt = T;
  const gw = (x1 - x0) / Math.max(categories.length, 1);
  const bw = Math.min(34, (gw * 0.72) / series.length);
  const y = (v: number) => yb - (v / top) * (yb - yt);
  const ticks = Array.from({ length: Math.round(top / step) + 1 }, (_, i) => Math.round(i * step * 1000) / 1000).filter((t) => t <= top + 1e-9);
  return (
    <figure ref={wrap}>
      <svg viewBox={`0 0 ${W} ${H}`} width={W} height={H} role="img" aria-label={ariaLabel} className="block max-w-full" style={{ fontFamily: ff }}>
        {ticks.map((t) => (
          <g key={t}><line x1={x0} x2={x1} y1={y(t)} y2={y(t)} stroke="var(--rule)" strokeDasharray={t === 0 ? undefined : "3 3"} />
            <text x={x0 - 6} y={y(t) + 3.5} textAnchor="end" fontSize="10.5" fill="var(--ink-3)" fontFamily="var(--font-mono)">{fmt(t, Math.abs(step * 10 - Math.round(step * 10)) < 1e-9 ? 1 : 2)}</text></g>
        ))}
        {yLabel && <text x={12} y={(yt + yb) / 2} fontSize="10.5" fill="var(--ink-2)" transform={`rotate(-90 12 ${(yt + yb) / 2})`} textAnchor="middle">{yLabel}</text>}
        {categories.map((c, ci) => {
          const gx = x0 + ci * gw + gw / 2;
          return (
            <g key={c}>
              {series.map((s, si) => {
                const v = s.values[ci];
                const cx = gx + (si - (series.length - 1) / 2) * (bw + 3);
                const ci95 = s.ci?.[ci];
                return v === null || v === undefined ? null : (
                  <g key={s.name}>
                    <rect x={cx - bw / 2} y={y(v)} width={bw} height={Math.max(0, yb - y(v))} fill={s.color} rx="1.5"><title>{`${s.name} · ${c}: ${fmt(v, decimals)}${ci95 ? ` (95% ${fmt(ci95[0], decimals)}–${fmt(ci95[1], decimals)})` : ""}`}</title></rect>
                    {ci95 && <g stroke="var(--ink)" strokeWidth="1.2"><line x1={cx} x2={cx} y1={y(ci95[0])} y2={y(ci95[1])} /><line x1={cx - 3} x2={cx + 3} y1={y(ci95[0])} y2={y(ci95[0])} /><line x1={cx - 3} x2={cx + 3} y1={y(ci95[1])} y2={y(ci95[1])} /></g>}
                    <text x={cx} y={y(ci95 ? ci95[1] : v) - 4} textAnchor="middle" fontSize="9.5" fill="var(--ink-2)" fontFamily="var(--font-mono)">{fmt(v, 2)}</text>
                  </g>
                );
              })}
              <text x={gx} y={yb + 16} textAnchor="middle" fontSize="11" fill="var(--ink)">{c}</text>
            </g>
          );
        })}
      </svg>
      <figcaption className="mt-1 flex flex-wrap gap-x-5 gap-y-1 text-[12.5px] text-ink2">
        {series.map((s) => <span key={s.name} className="inline-flex items-center gap-1.5"><span className="inline-block h-2.5 w-2.5 rounded-[2px]" style={{ background: s.color }} />{s.name}</span>)}
        {series.some((s) => s.ci) && <span>whiskers: 95% interval</span>}
      </figcaption>
    </figure>
  );
}

/** Reliability diagram on square-root axes (most predictions are small). */
export function ReliabilityPlot({ series, size = 380 }: { series: Array<{ name: string; color: string; bins: Array<{ mean_predicted: number; observed_rate: number; n: number }> }>; size?: number }) {
  const P = 46, S = size, inner = S - P - 14;
  const sx = (v: number) => P + Math.sqrt(Math.max(0, Math.min(1, v))) * inner;
  const sy = (v: number) => S - P - Math.sqrt(Math.max(0, Math.min(1, v))) * inner;
  const ticks = [0, 0.01, 0.05, 0.1, 0.25, 0.5, 1];
  return (
    <figure>
      <svg viewBox={`0 0 ${S} ${S}`} role="img" aria-label="Reliability diagram: observed frequency against mean predicted value" className="w-full max-w-[460px]" style={{ fontFamily: ff }}>
        {ticks.map((t) => (
          <g key={t}>
            <line x1={sx(t)} x2={sx(t)} y1={S - P} y2={14} stroke="var(--rule)" strokeDasharray="3 3" />
            <line x1={P} x2={S - 14} y1={sy(t)} y2={sy(t)} stroke="var(--rule)" strokeDasharray="3 3" />
            <text x={sx(t)} y={S - P + 14} fontSize="10" textAnchor="middle" fill="var(--ink-3)" fontFamily="var(--font-mono)">{t}</text>
            <text x={P - 7} y={sy(t) + 3.5} fontSize="10" textAnchor="end" fill="var(--ink-3)" fontFamily="var(--font-mono)">{t}</text>
          </g>
        ))}
        <line x1={sx(0)} y1={sy(0)} x2={sx(1)} y2={sy(1)} stroke="var(--ink-3)" strokeWidth="1.2" strokeDasharray="5 4" />
        {series.map((s) => (
          <g key={s.name}>
            <polyline fill="none" stroke={s.color} strokeWidth="1.8" points={s.bins.map((b) => `${sx(b.mean_predicted)},${sy(b.observed_rate)}`).join(" ")} />
            {s.bins.map((b, i) => <circle key={i} cx={sx(b.mean_predicted)} cy={sy(b.observed_rate)} r={3 + Math.min(4, Math.log10(b.n + 1) * 0.9)} fill={s.color} stroke="var(--surface)" strokeWidth="1"><title>{`${s.name}: predicted ${fmt(b.mean_predicted, 3)} → observed ${fmt(b.observed_rate, 3)} (n=${b.n})`}</title></circle>)}
          </g>
        ))}
        <text x={(P + S - 14) / 2} y={S - 8} fontSize="11" textAnchor="middle" fill="var(--ink-2)">mean predicted value (√ scale)</text>
        <text x={12} y={(S - P + 14) / 2} fontSize="11" textAnchor="middle" fill="var(--ink-2)" transform={`rotate(-90 12 ${(S - P + 14) / 2})`}>observed frequency (√ scale)</text>
      </svg>
      <figcaption className="mt-1 flex flex-wrap gap-x-5 gap-y-1 text-[12.5px] text-ink2">
        {series.map((s) => <span key={s.name} className="inline-flex items-center gap-1.5"><span className="inline-block h-0.5 w-4" style={{ background: s.color }} />{s.name}</span>)}
        <span className="inline-flex items-center gap-1.5"><span className="inline-block h-px w-4 border-t border-dashed border-ink3" />perfect calibration · dot size ~ bin count</span>
      </figcaption>
    </figure>
  );
}

/** Small multi-series line chart; null values break the line (used for raw acquisition rows). */
export function LineSeries({ series, height = 190, yLabel, ariaLabel }: { series: Series[]; height?: number; yLabel?: string; ariaLabel: string }) {
  const [wrap, W] = useWidth<HTMLElement>(640);
  const L = 54, R = 10, T = 10, B = 26;
  const vals = series.flatMap((s) => s.values).filter((v): v is number => v !== null);
  if (vals.length === 0) return <p className="text-sm text-ink2">No valid readings to plot.</p>;
  let lo = Math.min(...vals), hi = Math.max(...vals);
  if (hi - lo < 1e-9) { lo -= 1; hi += 1; }
  const pad = (hi - lo) * 0.08; lo -= pad; hi += pad;
  const n = Math.max(...series.map((s) => s.values.length), 2);
  const x = (i: number) => L + (i / (n - 1)) * (W - L - R);
  const y = (v: number) => height - B - ((v - lo) / (hi - lo)) * (height - B - T);
  const path = (vs: Array<number | null>) => vs.reduce<string>((d, v, i) => (v === null ? d : `${d}${vs[i - 1] === null || i === 0 ? "M" : "L"}${x(i).toFixed(1)},${y(v).toFixed(1)}`), "");
  return (
    <figure ref={wrap}>
      <svg viewBox={`0 0 ${W} ${height}`} width={W} height={height} role="img" aria-label={ariaLabel} className="block max-w-full" style={{ fontFamily: ff }}>
        {[0, 0.5, 1].map((t) => { const v = lo + t * (hi - lo); return <g key={t}><line x1={L} x2={W - R} y1={y(v)} y2={y(v)} stroke="var(--rule)" strokeDasharray="3 3" /><text x={L - 6} y={y(v) + 3.5} fontSize="10" textAnchor="end" fill="var(--ink-3)" fontFamily="var(--font-mono)">{fmt(v, 2)}</text></g>; })}
        {series.map((s) => <path key={s.name} d={path(s.values)} fill="none" stroke={s.color} strokeWidth="1.6" />)}
        <text x={(L + W - R) / 2} y={height - 6} fontSize="10.5" textAnchor="middle" fill="var(--ink-2)">cycle</text>
        {yLabel && <text x={11} y={height / 2} fontSize="10.5" textAnchor="middle" fill="var(--ink-2)" transform={`rotate(-90 11 ${height / 2})`}>{yLabel}</text>}
      </svg>
      <figcaption className="mt-1 flex flex-wrap gap-x-5 text-[12.5px] text-ink2">{series.map((s) => <span key={s.name} className="inline-flex items-center gap-1.5"><span className="inline-block h-0.5 w-4" style={{ background: s.color }} />{s.name}</span>)}</figcaption>
    </figure>
  );
}
