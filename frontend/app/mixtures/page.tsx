"use client";
import { useEffect, useRef, useState } from "react";
import { ChannelBars, HBarList } from "@/components/charts/Bars";
import { Heatmap } from "@/components/charts/Heatmap";
import { colorAt, CompositionBar } from "@/components/molecules/CompositionBar";
import { DescriptorBars } from "@/components/shared/Descriptors";
import { Button, Field, Input, Segmented } from "@/components/ui/controls";
import { EmptyState, ErrorState, Notice, SimulationNotice, SkeletonBlock } from "@/components/ui/feedback";
import { Icon } from "@/components/ui/Icon";
import { Caveat, PageHeader, Section } from "@/components/ui/structure";
import { useRun } from "@/hooks/useAsync";
import { useDebounced } from "@/hooks/useDebounced";
import { api, ApiRequestError } from "@/lib/api";
import { EXAMPLES } from "@/lib/examples";
import { cn, fmt, pct } from "@/lib/formatting";
import { validateMixture, validateSmiles } from "@/lib/validation";
import type { MixtureResponse } from "@/lib/types";

interface Comp { id: number; name: string; smiles: string; weight: number }

export default function MixtureLabPage() {
  const nextId = useRef(3);
  const [comps, setComps] = useState<Comp[]>([
    { id: 1, name: "Isoamyl acetate", smiles: "CC(C)CCOC(C)=O", weight: 3 },
    { id: 2, name: "Vanillin", smiles: "COc1cc(C=O)ccc1O", weight: 1 },
  ]);
  const [name, setName] = useState("");
  const [smiles, setSmiles] = useState("");
  const [addError, setAddError] = useState<string | null>(null);
  const [sniffs, setSniffs] = useState(1);
  const [res, setRes] = useState<MixtureResponse | null>(null);
  const [badIds, setBadIds] = useState<number[]>([]);
  const run = useRun((signal, payload: { components: Array<{ name: string; smiles: string; weight: number }>; sniffs: number }) => api.mixture({ ...payload, seed: 3, n_readings: 40 }, { signal }));

  const mixError = validateMixture(comps);
  const key = useDebounced(JSON.stringify([comps.map((c) => [c.name, c.smiles, c.weight]), sniffs]), 650);

  useEffect(() => {
    if (validateMixture(comps)) return;
    void (async () => {
      const r = await run.run({ components: comps.map(({ name: n, smiles: s, weight }) => ({ name: n, smiles: s, weight })), sniffs });
      if (r) { setRes(r); setBadIds([]); }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);

  useEffect(() => {
    const e = run.error;
    if (e instanceof ApiRequestError && e.code === "invalid_smiles") {
      const bad = ((e.details.components as Array<{ index: number }> | undefined) ?? []).map((b) => comps[b.index]?.id).filter((x): x is number => x !== undefined);
      setBadIds(bad);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [run.error]);

  const add = (n: string, s: string) => {
    const err = validateSmiles(s);
    if (err) { setAddError(err); return false; }
    if (comps.length >= 12) { setAddError("At most 12 components."); return false; }
    setAddError(null);
    setComps((c) => [...c, { id: nextId.current++, name: n.trim() || `Component ${c.length + 1}`, smiles: s.trim(), weight: 1 }]);
    return true;
  };
  const setW = (id: number, w: number) => setComps((c) => c.map((x) => (x.id === id ? { ...x, weight: w } : x)));
  const total = comps.reduce((s, c) => s + c.weight, 0);
  const normalise = () => total > 0 && setComps((c) => c.map((x) => ({ ...x, weight: Math.round((x.weight / total) * 100) / 10 })));

  return (
    <>
      <PageHeader eyebrow="Experiment · 04" title="Mixture Lab" description="Compose a mixture from aroma molecules, adjust the relative weights and watch the predicted odor profile and the simulated sensor response change." />
      <div className="grid gap-x-12 gap-y-10 lg:grid-cols-12">
        <aside className="space-y-7 lg:col-span-5">
          <Section title="Composition" aside={<Button size="sm" variant="ghost" onClick={normalise} disabled={total <= 0}>Normalise to 100%</Button>}>
            <ul className="divide-y divide-rule border-y border-rule" data-testid="components">
              {comps.map((c, i) => (
                <li key={c.id} className="py-3" data-testid="component-row">
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <p className="flex items-center gap-2 font-medium"><span className="inline-block h-2.5 w-2.5 shrink-0 rounded-[2px]" style={{ background: colorAt(i) }} />{c.name}</p>
                      <p className={cn("mono truncate text-[12px]", badIds.includes(c.id) ? "text-err-ink" : "text-ink3")} title={c.smiles}>{c.smiles}{badIds.includes(c.id) ? " — invalid SMILES" : ""}</p>
                    </div>
                    <button type="button" aria-label={`Remove ${c.name}`} disabled={comps.length === 1} onClick={() => setComps((x) => x.filter((y) => y.id !== c.id))}
                      className="rounded p-1.5 text-ink2 hover:bg-surface2 hover:text-ink disabled:opacity-30"><Icon name="trash" size={15} /></button>
                  </div>
                  <div className="mt-2 flex items-center gap-3">
                    <input type="range" className="min-w-0 flex-1" min={0} max={10} step={0.5} value={c.weight} aria-label={`Weight of ${c.name}`} onChange={(e) => setW(c.id, Number(e.target.value))} />
                    <span className="num w-20 shrink-0 text-right font-mono text-[12.5px] text-ink2">{c.weight.toFixed(1)} · {total > 0 ? pct(c.weight / total, 0) : "—"}</span>
                  </div>
                </li>
              ))}
            </ul>
            {mixError && <p role="alert" className="mt-2 text-[13px] text-err-ink">{mixError}</p>}
          </Section>

          <Section title="Add a compound">
            <form className="space-y-3" noValidate onSubmit={(e) => { e.preventDefault(); if (add(name, smiles)) { setName(""); setSmiles(""); } }}>
              <Field label="Name" htmlFor="mname"><Input id="mname" value={name} onChange={(e) => setName(e.target.value)} maxLength={40} placeholder="e.g. Linalool" data-testid="add-name" /></Field>
              <Field label="SMILES" htmlFor="msmiles" error={addError}><Input id="msmiles" mono spellCheck={false} value={smiles} onChange={(e) => setSmiles(e.target.value)} placeholder="CC(C)=CCCC(C)(O)C=C" data-testid="add-smiles" /></Field>
              <Button type="submit" icon="plus" data-testid="add-compound">Add compound</Button>
            </form>
            <p className="eyebrow mb-1.5 mt-5">Quick add</p>
            <div className="flex flex-wrap gap-1.5">{EXAMPLES.slice(0, 6).filter(([, s]) => !comps.some((c) => c.smiles === s)).map(([n, s]) => <button type="button" key={n} onClick={() => add(n, s)} className="rounded-sm border border-rule2 px-2 py-1 text-[12.5px] text-ink2 hover:bg-surface2 hover:text-ink">+ {n}</button>)}</div>
          </Section>

          <Section title="Simulated measurement">
            <Field label="Averaged sniffs"><Segmented label="Averaged sniffs" options={[1, 3, 5, 10].map((v) => ({ value: v, label: `${v}×` }))} value={sniffs} onChange={setSniffs} /></Field>
          </Section>
        </aside>

        <div className="min-w-0 space-y-10 lg:col-span-7">
          <Notice kind="warn" title="Weights are model inputs">Relative weights are inputs to the model, not validated physical concentrations. The profile is a weighted average of single-molecule predictions; real olfactory mixtures are non-linear.</Notice>
          <Section title="Normalised composition" aside={run.loading ? "updating…" : "live"}><CompositionBar parts={comps.map((c) => ({ name: c.name, value: c.weight }))} /></Section>
          {run.error && !(run.error instanceof ApiRequestError && run.error.code === "invalid_smiles") && <ErrorState error={run.error} title="The mixture could not be predicted" />}
          {run.error instanceof ApiRequestError && run.error.code === "invalid_smiles" && <ErrorState error={run.error} title="Fix the highlighted compound" />}
          {!res && !run.error && (mixError ? <EmptyState title="Nothing to predict yet">{mixError}</EmptyState> : <SkeletonBlock lines={8} />)}
          {res && (
            <div className={cn("space-y-10 transition-opacity", run.loading && "opacity-60")} data-testid="mixture-result">
              <Section title="Predicted odor profile"><DescriptorBars items={res.top} kind={res.value_kind} limit={10} ariaLabel="Mixture odor descriptors" /><Caveat>{res.caveat}</Caveat></Section>

              <Section title="How each compound contributes" aside="value of the mixture's top descriptors, per compound">
                <div className="scroll-x rounded-md border border-rule">
                  <table className="w-full min-w-max text-[13px]">
                    <thead><tr className="border-b border-rule2 bg-surface2/60 text-left text-[12px] text-ink2"><th className="px-3 py-2 font-medium">Descriptor</th><th className="px-3 py-2 font-medium">Mixture</th>{res.components.map((c, i) => <th key={c.name + i} className="px-3 py-2 font-medium"><span className="mr-1.5 inline-block h-2 w-2 rounded-[2px]" style={{ background: colorAt(i) }} />{c.name}</th>)}</tr></thead>
                    <tbody>
                      {res.top.slice(0, 8).map((t) => (
                        <tr key={t.label} className="border-b border-rule last:border-0">
                          <td className="px-3 py-1.5">{t.label}{t.pooled_calibration && <sup className="text-citrus-ink">†</sup>}</td>
                          <td className="px-3 py-1.5"><span className="num font-mono font-medium">{fmt(t.value, 2)}</span></td>
                          {res.components.map((c, i) => <td key={i} className="px-3 py-1.5"><span className="num font-mono text-ink2">{fmt(c.profile[t.label], 2)}</span></td>)}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Section>

              <Section title="Simulated sensor response" aside={`mean ± sd over ${res.sensor.n_readings} readings`}>
                <SimulationNotice />
                <div className="mt-4 grid gap-x-8 gap-y-6 xl:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
                  <ChannelBars values={res.sensor.mean} std={res.sensor.std} roles={res.sensor.roles} animateKey={key} height={170} />
                  <div><p className="eyebrow mb-2">E-nose verdicts</p>
                    <HBarList ariaLabel="E-nose verdicts for the simulated mixture" max={res.sensor.n_readings} labelWidth="10rem" items={res.sensor.verdicts.map((v) => ({ label: v.label, value: v.count, display: String(v.count) }))} format={(v) => String(v)} />
                    <p className="mt-2 text-[12px] text-ink2">Mixtures that are not one of the six trained recipes are out-of-distribution for the classifier.</p>
                  </div>
                </div>
              </Section>

              {res.sweep_matrix && res.sweep_between && (
                <Section title="Ratio sweep" aside={`${res.sweep_between[0]} → ${res.sweep_between[1]}`}>
                  <Heatmap caption="Predicted descriptor values as the weight shifts between the first two compounds" rows={res.sweep_matrix.labels} cols={res.sweep_matrix.weights_b.map((w) => `${Math.round(w * 100)}%`)}
                    values={res.sweep_matrix.values} max={Math.max(0.2, ...res.sweep_matrix.values.flat())} format={(v) => v.toFixed(2)} rowHeader={`share of ${res.sweep_between[1]}`} />
                  <Caveat>Each column re-runs the mixture predictor with the first two compounds at that ratio; other components are ignored in the sweep.</Caveat>
                </Section>
              )}
            </div>
          )}
        </div>
      </div>
    </>
  );
}
