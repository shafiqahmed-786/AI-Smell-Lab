import { Heatmap } from "@/components/charts/Heatmap";
import { pct, titleCase } from "@/lib/formatting";
import type { EnoseResults } from "@/lib/types";

export function StressTable({ results }: { results: EnoseResults }) {
  const known = Object.keys(results.rows[0]?.scenarios ?? {}).filter((k) => !results.rows[0]?.scenarios[k]?.unknown_scenario);
  const unknown = Object.keys(results.rows[0]?.scenarios ?? {}).filter((k) => results.rows[0]?.scenarios[k]?.unknown_scenario);
  const names = results.rows.map((r) => `${r.regime === "randomized" ? "rand" : "narrow"} · ${r.classifier}`);
  const selIdx = results.rows.findIndex((r) => r.regime === "randomized" && r.classifier === results.selected.classifier + (results.selected.uses_humidity_reading ? "+hum" : ""));
  return (
    <div className="space-y-8">
      <div>
        <p className="mb-2 text-[13px] text-ink2">Accuracy on held-out <b>simulated</b> scenarios, by training regime and classifier. Outlined row = deployed classifier.</p>
        <Heatmap caption="E-nose accuracy by classifier and stress scenario" rows={names} cols={known.map((k) => titleCase(k))} colTitles={known.map((k) => results.scenario_descriptions[k] ?? k)}
          values={results.rows.map((r) => known.map((k) => r.scenarios[k]?.accuracy ?? null))} min={0.3} max={1} highlightRow={selIdx} rowHeader="regime · classifier" />
      </div>
      <div className="grid gap-8 lg:grid-cols-2">
        <div>
          <p className="mb-2 text-[13px] text-ink2">Unknown inputs: share correctly rejected at the 5% false-rejection budget (higher is better).</p>
          <Heatmap caption="Correct rejection rate for unknown inputs" rows={names} cols={unknown.map((k) => titleCase(k))} values={results.rows.map((r) => unknown.map((k) => r.scenarios[k]?.correct_rejection_rate ?? null))} format={(v) => pct(v, 0)} highlightRow={selIdx} />
        </div>
        <div>
          <p className="mb-2 text-[13px] text-ink2">Confusion matrix, deployed classifier, standard simulated scenario (row-normalised; hover for counts).</p>
          <Heatmap caption="Confusion matrix" rows={results.confusion_matrix.labels} cols={results.confusion_matrix.labels.map((l) => l.replace("Wood Smoke", "Wood S."))}
            values={results.confusion_matrix.matrix.map((row) => { const s = row.reduce((a, b) => a + b, 0) || 1; return row.map((v) => v / s); })} format={(v) => pct(v, 0)} rowHeader="true ↓ / predicted →"
            cellTitle={(r, c) => `${results.confusion_matrix.labels[r]} → ${results.confusion_matrix.labels[c]}: ${results.confusion_matrix.matrix[r]?.[c] ?? 0}`} />
        </div>
      </div>
    </div>
  );
}
