/** Deterministic force-directed layout for small molecular graphs (an atom–bond graph, NOT a skeletal-formula depiction). */

function mulberry32(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export type Pt = [number, number];

export function forceLayout(n: number, bonds: ReadonlyArray<readonly [number, number, number]>, seed = 7, iterations = 420): Pt[] {
  if (n === 0) return [];
  const rnd = mulberry32(seed + n * 31);
  const pos: Pt[] = Array.from({ length: n }, (_, i) => {
    const a = (i / n) * Math.PI * 2 + rnd() * 0.6;
    return [Math.cos(a) * (1 + rnd() * 0.5), Math.sin(a) * (1 + rnd() * 0.5)];
  });
  const L = 1;                                              // ideal bond length
  let temp = 0.5;
  for (let it = 0; it < iterations; it++) {
    const disp: Pt[] = pos.map(() => [0, 0]);
    for (let i = 0; i < n; i++) {
      for (let j = i + 1; j < n; j++) {
        const pi = pos[i] as Pt, pj = pos[j] as Pt;
        let dx = pi[0] - pj[0], dy = pi[1] - pj[1];
        const d2 = dx * dx + dy * dy + 1e-4;
        const f = (L * L * 1.15) / d2;                      // repulsion ~ 1/d
        dx *= f; dy *= f;
        (disp[i] as Pt)[0] += dx; (disp[i] as Pt)[1] += dy;
        (disp[j] as Pt)[0] -= dx; (disp[j] as Pt)[1] -= dy;
      }
    }
    for (const [a, b] of bonds) {
      const pa = pos[a] as Pt, pb = pos[b] as Pt;
      const dx = pa[0] - pb[0], dy = pa[1] - pb[1];
      const d = Math.sqrt(dx * dx + dy * dy) + 1e-6;
      const f = ((d - L) / d) * 0.9;                        // spring toward ideal length
      (disp[a] as Pt)[0] -= dx * f; (disp[a] as Pt)[1] -= dy * f;
      (disp[b] as Pt)[0] += dx * f; (disp[b] as Pt)[1] += dy * f;
    }
    for (let i = 0; i < n; i++) {
      const p = pos[i] as Pt, d = disp[i] as Pt;
      d[0] -= p[0] * 0.04; d[1] -= p[1] * 0.04;             // weak gravity keeps components together
      const m = Math.sqrt(d[0] * d[0] + d[1] * d[1]) + 1e-9;
      const s = Math.min(m, temp) / m;
      p[0] += d[0] * s; p[1] += d[1] * s;
    }
    temp = Math.max(0.01, temp * 0.985);
  }
  return pos;
}

/** Fit points into a width×height box with padding, preserving aspect ratio. */
export function fitPoints(pts: Pt[], width: number, height: number, pad: number): Pt[] {
  if (pts.length === 0) return [];
  const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
  const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
  const sx = (width - 2 * pad) / Math.max(x1 - x0, 1e-6), sy = (height - 2 * pad) / Math.max(y1 - y0, 1e-6);
  const s = Math.min(sx, sy, 70);
  const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
  return pts.map((p) => [width / 2 + (p[0] - cx) * s, height / 2 + (p[1] - cy) * s]);
}
