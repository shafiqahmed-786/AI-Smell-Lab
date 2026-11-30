"use client";
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { useTheme } from "@/providers/ThemeProvider";

const LIGHT = ["#315b49", "#d5a34d", "#5d6b7a", "#bf6a52", "#8a9c86", "#7b8450", "#3f7f84", "#a8792d", "#9a5a45", "#4d6f94", "#5f7f3f", "#8a6a82"];
const DARK = ["#93c4aa", "#e0b462", "#8fa1b3", "#e28d75", "#9db09a", "#a5ad76", "#6fb5ba", "#d0a24e", "#d08a72", "#7fa6d1", "#94b36a", "#c09ab6"];
export const clusterColor = (c: number, dark: boolean): string => (dark ? DARK : LIGHT)[c % 12] ?? "#888";

interface Props {
  x: number[]; y: number[]; cluster: number[]; activeCluster: number | null; selected: number | null;
  onSelect: (i: number | null) => void; tooltip: (i: number) => ReactNode; height?: number;
}

/** Canvas scatter for ~5k points: grid-indexed hover, cluster filter, selection ring, theme-aware, HiDPI. */
export function ScatterCanvas({ x, y, cluster, activeCluster, selected, onSelect, tooltip, height = 560 }: Props) {
  const { resolved } = useTheme();
  const wrap = useRef<HTMLDivElement>(null);
  const cv = useRef<HTMLCanvasElement>(null);
  const [w, setW] = useState(320);
  const [hover, setHover] = useState<{ i: number; px: number; py: number } | null>(null);
  const dark = resolved === "dark";

  useEffect(() => {
    const el = wrap.current;
    if (!el) return;
    const ro = new ResizeObserver(() => setW(Math.max(280, Math.floor(el.clientWidth))));
    ro.observe(el);
    setW(Math.max(280, Math.floor(el.clientWidth)));
    return () => ro.disconnect();
  }, []);

  const bounds = useMemo(() => {
    let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
    for (let i = 0; i < x.length; i++) { const a = x[i] ?? 0, b = y[i] ?? 0; if (a < x0) x0 = a; if (a > x1) x1 = a; if (b < y0) y0 = b; if (b > y1) y1 = b; }
    return { x0, x1, y0, y1 };
  }, [x, y]);

  const proj = useMemo(() => {
    const pad = 18, sx = (w - 2 * pad) / (bounds.x1 - bounds.x0 || 1), sy = (height - 2 * pad) / (bounds.y1 - bounds.y0 || 1);
    const px = new Float32Array(x.length), py = new Float32Array(x.length);
    for (let i = 0; i < x.length; i++) { px[i] = pad + ((x[i] ?? 0) - bounds.x0) * sx; py[i] = height - pad - ((y[i] ?? 0) - bounds.y0) * sy; }
    const cell = 14, grid = new Map<number, number[]>();
    for (let i = 0; i < x.length; i++) { const k = Math.floor((px[i] ?? 0) / cell) * 4096 + Math.floor((py[i] ?? 0) / cell); const g = grid.get(k); if (g) g.push(i); else grid.set(k, [i]); }
    return { px, py, grid, cell };
  }, [x, y, w, height, bounds]);

  useEffect(() => {
    const c = cv.current;
    if (!c) return;
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    c.width = Math.floor(w * dpr); c.height = Math.floor(height * dpr);
    const g = c.getContext("2d");
    if (!g) return;
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.clearRect(0, 0, w, height);
    const faint = dark ? "rgba(240,242,236,0.08)" : "rgba(32,37,34,0.07)";
    g.strokeStyle = faint; g.lineWidth = 1;
    for (let i = 1; i < 6; i++) { g.beginPath(); g.moveTo((w / 6) * i, 0); g.lineTo((w / 6) * i, height); g.stroke(); g.beginPath(); g.moveTo(0, (height / 6) * i); g.lineTo(w, (height / 6) * i); g.stroke(); }
    const draw = (dim: boolean) => {
      for (let k = 0; k < 12; k++) {
        const inFilter = activeCluster === null || activeCluster === k;
        if (inFilter === dim) continue;
        g.fillStyle = dim ? (dark ? "rgba(166,176,167,0.22)" : "rgba(90,99,92,0.2)") : clusterColor(k, dark);
        g.beginPath();
        for (let i = 0; i < x.length; i++) {
          if (cluster[i] !== k) continue;
          const a = proj.px[i] ?? 0, b = proj.py[i] ?? 0;
          g.moveTo(a + 2.3, b); g.arc(a, b, 2.3, 0, Math.PI * 2);
        }
        g.fill();
      }
    };
    draw(true); draw(false);
    const ring = (i: number | null, r: number, color: string) => {
      if (i === null) return;
      g.strokeStyle = color; g.lineWidth = 2; g.beginPath(); g.arc(proj.px[i] ?? 0, proj.py[i] ?? 0, r, 0, Math.PI * 2); g.stroke();
    };
    ring(hover?.i ?? null, 6, dark ? "#f0f2ec" : "#202522");
    ring(selected, 8, dark ? "#e0b462" : "#85600f");
  }, [w, height, dark, x, y, cluster, activeCluster, selected, hover, proj]);

  const nearest = useCallback((mx: number, my: number): number | null => {
    const cx = Math.floor(mx / proj.cell), cy = Math.floor(my / proj.cell);
    let best: number | null = null, bd = 11 * 11;
    for (let dx = -1; dx <= 1; dx++) for (let dy = -1; dy <= 1; dy++) {
      for (const i of proj.grid.get((cx + dx) * 4096 + (cy + dy)) ?? []) {
        if (activeCluster !== null && cluster[i] !== activeCluster) continue;
        const ddx = (proj.px[i] ?? 0) - mx, ddy = (proj.py[i] ?? 0) - my, d = ddx * ddx + ddy * ddy;
        if (d < bd) { bd = d; best = i; }
      }
    }
    return best;
  }, [proj, activeCluster, cluster]);

  const at = (e: { clientX: number; clientY: number }) => { const r = cv.current?.getBoundingClientRect(); return r ? { mx: e.clientX - r.left, my: e.clientY - r.top } : { mx: 0, my: 0 }; };

  return (
    <div ref={wrap} className="relative w-full max-w-full select-none" style={{ height }}>
      <canvas ref={cv} data-testid="odor-canvas" role="img" aria-label={`Scatter plot of ${x.length.toLocaleString("en-US")} molecules, PCA projection. Use the cluster list and the SMILES search to explore without a pointer.`}
        style={{ width: w, maxWidth: "100%", height, cursor: hover ? "pointer" : "crosshair", touchAction: "manipulation" }} className="rounded-md border border-rule bg-surface"
        onPointerMove={(e) => { const { mx, my } = at(e); const i = nearest(mx, my); setHover(i === null ? null : { i, px: mx, py: my }); }}
        onPointerLeave={() => setHover(null)}
        onClick={(e) => { const { mx, my } = at(e); onSelect(nearest(mx, my)); }} />
      {hover && (
        <div role="tooltip" className="pointer-events-none absolute z-10 max-w-[18rem] rounded-md border border-rule2 bg-surface px-2.5 py-1.5 text-[12.5px] shadow-[var(--shadow)]"
          style={{ left: Math.min(hover.px + 14, w - 220), top: Math.max(hover.py - 12, 4) }}>{tooltip(hover.i)}</div>
      )}
    </div>
  );
}
