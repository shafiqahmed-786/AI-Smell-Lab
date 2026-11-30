"use client";
import { useMemo } from "react";
import { fitPoints, forceLayout, type Pt } from "@/lib/layout";
import type { MoleculeGraph } from "@/lib/types";

const W = 380, H = 270;
const COLOR: Record<string, string> = { O: "var(--c4)", N: "var(--c3)", S: "var(--c2)", F: "var(--c6)", Cl: "var(--c6)", Br: "var(--c6)", I: "var(--c6)", P: "var(--c2)" };

/** Atom–bond graph with a force layout. Honest about what it is: it is not a skeletal structure drawing. */
export function MoleculeGraphView({ graph, svg }: { graph: MoleculeGraph; svg?: string | null }) {
  const pts = useMemo<Pt[]>(() => fitPoints(forceLayout(graph.atoms.length, graph.bonds), W, H, 30), [graph]);
  if (svg) {
    return <div role="img" aria-label="Molecular structure (RDKit)" className="[&_svg]:h-auto [&_svg]:w-full" dangerouslySetInnerHTML={{ __html: svg }} />;
  }
  const at = (i: number): Pt => pts[i] ?? [0, 0];
  return (
    <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Atom–bond graph with ${graph.atoms.length} atoms and ${graph.bonds.length} bonds`} className="w-full" data-testid="molecule-graph">
      {graph.bonds.map(([a, b, order], k) => {
        const [x1, y1] = at(a), [x2, y2] = at(b);
        const dx = x2 - x1, dy = y2 - y1, len = Math.hypot(dx, dy) || 1;
        const nx = -dy / len, ny = dx / len;
        const offs = order === 3 ? [-3.2, 0, 3.2] : order === 2 ? [-2.2, 2.2] : [0];
        return (
          <g key={k} stroke="var(--ink-2)" strokeWidth="1.4" strokeLinecap="round">
            {offs.map((o, i) => <line key={i} x1={x1 + nx * o} y1={y1 + ny * o} x2={x2 + nx * o} y2={y2 + ny * o} />)}
            {order === 1.5 && <><line x1={x1} y1={y1} x2={x2} y2={y2} /><line x1={x1 + nx * 3.6} y1={y1 + ny * 3.6} x2={x2 + nx * 3.6} y2={y2 + ny * 3.6} strokeDasharray="3 3" opacity="0.75" /></>}
          </g>
        );
      })}
      {graph.atoms.map((a) => {
        const [x, y] = at(a.i);
        const hetero = a.symbol !== "C";
        const label = hetero || a.charge !== 0 || graph.bonds.every(([p, q]) => p !== a.i && q !== a.i);
        const hTxt = a.h > 0 && hetero ? `H${a.h > 1 ? a.h : ""}` : "";
        const chg = a.charge ? `${a.charge > 0 ? "+" : "−"}${Math.abs(a.charge) > 1 ? Math.abs(a.charge) : ""}` : "";
        return (
          <g key={a.i}>
            <title>{`${a.symbol}${a.aromatic ? " (aromatic)" : ""}${a.h ? `, ${a.h} H` : ""}${a.charge ? `, charge ${a.charge}` : ""}`}</title>
            {label ? (
              <>
                <circle cx={x} cy={y} r={9.5} fill="var(--surface)" stroke="none" />
                <text x={x} y={y + 4} textAnchor="middle" fontSize="12.5" fontWeight="600" fill={COLOR[a.symbol] ?? "var(--ink)"} fontFamily="var(--font-mono)">
                  {a.symbol}{hTxt}{chg && <tspan dy="-5" fontSize="9">{chg}</tspan>}
                </text>
              </>
            ) : <circle cx={x} cy={y} r={2.6} fill="var(--ink-2)" />}
          </g>
        );
      })}
    </svg>
  );
}
