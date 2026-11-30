import { cn, fmt } from "@/lib/formatting";

/** Accessible table-based heatmap. Cell tint = value on [min, max]; null cells render as an em dash. */
export function Heatmap({ rows, cols, values, min = 0, max = 1, format = (v) => fmt(v, 2), highlightRow, rowHeader = "", caption, colTitles, cellTitle }: {
  rows: string[]; cols: string[]; values: Array<Array<number | null>>; min?: number; max?: number; format?: (v: number) => string;
  highlightRow?: number; rowHeader?: string; caption: string; colTitles?: string[]; cellTitle?: (r: number, c: number, v: number | null) => string;
}) {
  return (
    <div className="scroll-x rounded-md border border-rule">
      <table className="w-full min-w-max border-collapse text-[12.5px]">
        <caption className="sr-only">{caption}</caption>
        <thead>
          <tr className="border-b border-rule2 bg-surface2/60">
            <th scope="col" className="px-3 py-2 text-left text-[12px] font-medium text-ink2">{rowHeader}</th>
            {cols.map((c, i) => <th key={c} scope="col" title={colTitles?.[i]} className="px-2 py-2 text-center text-[11.5px] font-medium leading-tight text-ink2">{c}</th>)}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, ri) => (
            <tr key={r} className={cn("border-b border-rule last:border-0", ri === highlightRow && "outline outline-1 -outline-offset-1 outline-accent")}>
              <th scope="row" className="whitespace-nowrap px-3 py-1.5 text-left font-mono text-[12px] font-normal text-ink">{r}</th>
              {cols.map((c, ci) => {
                const v = values[ri]?.[ci] ?? null;
                const t = v === null ? 0 : Math.max(0, Math.min(1, (v - min) / (max - min || 1)));
                return (
                  <td key={c} title={cellTitle?.(ri, ci, v)} className="num px-2 py-1.5 text-center font-mono"
                    style={v === null ? undefined : { background: `color-mix(in oklab, var(--accent-solid) ${Math.round(t * 62)}%, var(--surface))` }}>
                    {v === null ? <span className="text-ink3">—</span> : format(v)}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
