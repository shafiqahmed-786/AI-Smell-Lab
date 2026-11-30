"use client";
import { useMemo, useState, type ReactNode } from "react";
import { cn } from "@/lib/formatting";
import { Button, Input } from "./controls";
import { Icon } from "./Icon";

export interface Column<T> {
  key: string; header: string; cell?: (row: T) => ReactNode; sort?: (row: T) => number | string | null;
  align?: "left" | "right"; mono?: boolean; className?: string;
}

export function DataTable<T>({ columns, rows, getKey, pageSize = 15, searchText, caption, initialSort, empty = "No rows." }: {
  columns: Column<T>[]; rows: T[]; getKey: (r: T, i: number) => string; pageSize?: number; searchText?: (r: T) => string;
  caption?: string; initialSort?: { key: string; dir: "asc" | "desc" }; empty?: string;
}) {
  const [q, setQ] = useState("");
  const [page, setPage] = useState(0);
  const [sort, setSort] = useState(initialSort ?? null);

  const view = useMemo(() => {
    let r = rows;
    if (q && searchText) { const n = q.toLowerCase(); r = r.filter((x) => searchText(x).toLowerCase().includes(n)); }
    const col = sort ? columns.find((c) => c.key === sort.key) : undefined;
    if (col?.sort && sort) {
      const f = col.sort, d = sort.dir === "asc" ? 1 : -1;
      r = [...r].sort((a, b) => {
        const x = f(a), y = f(b);
        if (x === null && y === null) return 0;
        if (x === null) return 1;
        if (y === null) return -1;
        return (x < y ? -1 : x > y ? 1 : 0) * d;
      });
    }
    return r;
  }, [rows, q, sort, columns, searchText]);

  const pages = Math.max(1, Math.ceil(view.length / pageSize));
  const cur = Math.min(page, pages - 1);
  const slice = view.slice(cur * pageSize, cur * pageSize + pageSize);

  return (
    <div className="space-y-3">
      {searchText && (
        <Input type="search" aria-label="Filter rows" placeholder="Filter…" value={q} onChange={(e) => { setQ(e.target.value); setPage(0); }} className="max-w-xs" />
      )}
      <div className="scroll-x rounded-md border border-rule">
        <table className="w-full min-w-max border-collapse text-[13.5px]">
          {caption && <caption className="sr-only">{caption}</caption>}
          <thead>
            <tr className="border-b border-rule2 bg-surface2/60 text-left">
              {columns.map((c) => {
                const active = sort?.key === c.key;
                return (
                  <th key={c.key} scope="col" aria-sort={active ? (sort?.dir === "asc" ? "ascending" : "descending") : undefined}
                    className={cn("whitespace-nowrap px-3 py-2 text-[12px] font-medium text-ink2", c.align === "right" && "text-right")}>
                    {c.sort ? (
                      <button type="button" className="inline-flex items-center gap-1 hover:text-ink" onClick={() => setSort(active && sort?.dir === "desc" ? { key: c.key, dir: "asc" } : { key: c.key, dir: "desc" })}>
                        {c.header}{active && <Icon name="chevronDown" size={12} className={cn(sort?.dir === "asc" && "rotate-180")} />}
                      </button>
                    ) : c.header}
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody>
            {slice.length === 0 && <tr><td colSpan={columns.length} className="px-3 py-6 text-center text-ink2">{empty}</td></tr>}
            {slice.map((r, i) => (
              <tr key={getKey(r, cur * pageSize + i)} className="border-b border-rule last:border-0 hover:bg-surface2/50">
                {columns.map((c) => (
                  <td key={c.key} className={cn("px-3 py-2 align-top", c.align === "right" && "text-right", c.mono && "num font-mono text-[12.5px]", c.className)}>
                    {c.cell ? c.cell(r) : String((r as Record<string, unknown>)[c.key] ?? "—")}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {pages > 1 && (
        <div className="flex items-center justify-between text-[13px] text-ink2">
          <span className="num">{view.length.toLocaleString("en-US")} rows · page {cur + 1} of {pages}</span>
          <div className="flex gap-2">
            <Button size="sm" variant="secondary" disabled={cur === 0} onClick={() => setPage(cur - 1)}>Previous</Button>
            <Button size="sm" variant="secondary" disabled={cur >= pages - 1} onClick={() => setPage(cur + 1)}>Next</Button>
          </div>
        </div>
      )}
    </div>
  );
}
