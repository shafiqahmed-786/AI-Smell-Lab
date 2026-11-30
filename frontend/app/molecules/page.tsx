"use client";
import { useEffect, useState, type FormEvent } from "react";
import { HBarList } from "@/components/charts/Bars";
import { MoleculeGraphView } from "@/components/molecules/MoleculeGraphView";
import { DescriptorBars } from "@/components/shared/Descriptors";
import { Button, Chip, Field, Input, Select } from "@/components/ui/controls";
import { EmptyState, ErrorState, Notice, SkeletonBlock } from "@/components/ui/feedback";
import { Caveat, DL, PageHeader, Section } from "@/components/ui/structure";
import { useRun } from "@/hooks/useAsync";
import { api, ApiRequestError } from "@/lib/api";
import { EXAMPLES } from "@/lib/examples";
import { fmt, fmtInt } from "@/lib/formatting";
import { validateSmiles } from "@/lib/validation";
import type { MoleculePrediction } from "@/lib/types";


export default function MoleculeExplorerPage() {
  const [smiles, setSmiles] = useState("COc1cc(C=O)ccc1O");
  const [touched, setTouched] = useState(false);
  const [showAll, setShowAll] = useState(false);
  const [label, setLabel] = useState<string | null>(null);
  const run = useRun((signal, s: string, explain?: string) => api.predictMolecule({ smiles: s, top_k: 138, similar_k: 6, explain_label: explain }, { signal }));
  const [shown, setShown] = useState<MoleculePrediction | null>(null);
  const clientError = touched ? validateSmiles(smiles) : null;
  const serverError = run.error instanceof ApiRequestError && run.error.code === "invalid_smiles" ? run.error.message : null;

  const predict = async (s = smiles, explain?: string) => {
    setTouched(true);
    if (validateSmiles(s)) return;
    const r = await run.run(s.trim(), explain);
    if (r) { setShown(r); setLabel(r.explanation?.label ?? r.predictions[0]?.label ?? null); }
  };
  useEffect(() => {
    const q = new URLSearchParams(window.location.search).get("smiles");
    if (q) { setSmiles(q); void predict(q); } else void predict(); // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  const onSubmit = (e: FormEvent) => { e.preventDefault(); void predict(); };
  const r = shown;

  return (
    <>
      <PageHeader eyebrow="Experiment · 02" title="Molecule Explorer" description="Enter a molecule as SMILES and see its 138-descriptor odor prediction, the model attribution behind the top descriptor, and the most similar molecules in the reference set." />
      <form onSubmit={onSubmit} className="mb-10 grid gap-4 border-b border-rule pb-8 lg:grid-cols-12" noValidate>
        <div className="lg:col-span-7">
          <Field label="SMILES" htmlFor="smiles" error={clientError ?? serverError} hint="Examples: ethanol is CCO · benzene is c1ccccc1">
            <Input id="smiles" mono value={smiles} spellCheck={false} autoComplete="off" onChange={(e) => setSmiles(e.target.value)} onBlur={() => setTouched(true)} aria-invalid={!!(clientError ?? serverError)} placeholder="COc1cc(C=O)ccc1O" data-testid="smiles-input" />
          </Field>
        </div>
        <div className="lg:col-span-3">
          <Field label="Preset compound" htmlFor="preset">
            <Select id="preset" value="" onChange={(e) => { if (e.target.value) { setSmiles(e.target.value); void predict(e.target.value); } }} data-testid="preset">
              <option value="">Choose…</option>
              {EXAMPLES.map(([n, s]) => <option key={n} value={s}>{n}</option>)}
            </Select>
          </Field>
        </div>
        <div className="flex items-end lg:col-span-2"><Button type="submit" variant="primary" className="w-full" loading={run.loading} icon="play" data-testid="predict">Predict</Button></div>
      </form>

      {run.error && !serverError && <ErrorState error={run.error} onRetry={() => predict()} />}
      {!r && !run.error && <SkeletonBlock lines={8} />}
      {r && (
        <div className="grid gap-x-12 gap-y-10 lg:grid-cols-12" data-testid="molecule-result">
          <div className="space-y-8 lg:col-span-5">
            <Section title="Structure" aside={r.structure_svg ? "RDKit depiction" : "atom–bond graph"}>
              <div className="rounded-md border border-rule bg-surface p-3"><MoleculeGraphView graph={r.graph} svg={r.structure_svg} /></div>
              <p className="mt-2 text-[12.5px] text-ink2">{r.structure_note}</p>
              <p className="mono mt-2 break-all text-[13px]" data-testid="smiles-echo">{r.smiles}</p>
            </Section>
            <Section title="Properties">
              <DL items={[["Formula", <span key="f" className="mono">{r.properties.formula}</span>], ["Molecular weight", `${fmt(r.properties.mol_weight, 2)} g/mol`], ["Heavy atoms", fmtInt(r.properties.heavy_atoms)], ["Rings", r.properties.rings], ["Aromatic rings", r.properties.aromatic_rings]]} />
              <div className="mt-3 flex flex-wrap gap-1.5">{Object.entries(r.properties.functional_groups).length ? Object.entries(r.properties.functional_groups).map(([k, n]) => <Chip key={k} tone="accent">{k.replace(/_/g, " ")}{n > 1 ? ` ×${n}` : ""}</Chip>) : <span className="text-[13px] text-ink2">No functional groups detected.</span>}</div>
            </Section>
            {r.in_reference_set && (
              <Notice kind="warn" title="In the reference set">This structure is part of the OpenPOM reference data, so the model may have seen it. The prediction is not an independent test. Annotated odors: {r.reference_annotations.join(", ") || "—"}.</Notice>
            )}
          </div>

          <div className="min-w-0 space-y-10 lg:col-span-7">
            <Section title="Predicted odor descriptors" aside={`${r.n_descriptors} ranked`}>
              <DescriptorBars items={r.predictions} kind={r.value_kind} limit={showAll ? 138 : 15} ariaLabel="Predicted odor descriptors" max={Math.max(0.1, r.predictions[0]?.value ?? 0.1)} />
              <Button size="sm" variant="ghost" className="mt-3" onClick={() => setShowAll((s) => !s)}>{showAll ? "Show top 15" : "Show all 138"}</Button>
              <Caveat>{r.caveats[0]} {r.calibration_note}</Caveat>
            </Section>

            <Section title="Model attribution" aside="why this descriptor?">
              <div className="mb-3 max-w-sm"><Field label="Explain descriptor" htmlFor="explain">
                <Select id="explain" value={label ?? ""} onChange={(e) => { setLabel(e.target.value); void predict(smiles, e.target.value); }}>
                  {r.predictions.slice(0, 20).map((p) => <option key={p.label} value={p.label}>{p.label}</option>)}
                </Select></Field></div>
              {r.explanation ? (
                <div className="space-y-3">
                  <p className="text-[12.5px] text-ink2">Source: {r.explanation.source} · agreement with the deployed model (mean Spearman) {fmt(r.explanation.fidelity_mean_spearman, 2)}</p>
                  <HBarList ariaLabel="Fingerprint-bit contributions" max={Math.max(0.01, ...r.explanation.bits.map((b) => Math.abs(b.contribution)))} labelWidth="5.5rem"
                    items={r.explanation.bits.map((b) => ({ label: `bit ${b.bit}`, value: Math.abs(b.contribution), display: `${b.contribution >= 0 ? "+" : "−"}${Math.abs(b.contribution).toFixed(3)}`, title: b.environments.join(" · "), color: b.contribution >= 0 ? "var(--c1)" : "var(--c4)" }))} />
                  <dl className="grid gap-3 border-t border-rule pt-3 text-[12.5px] sm:grid-cols-3">
                    {Object.entries(r.explanation.disclaimer).map(([k, v]) => <div key={k}><dt className="eyebrow !text-[10px]">{k.replace(/_/g, " ")}</dt><dd className="mt-0.5 text-ink2">{v}</dd></div>)}
                  </dl>
                </div>
              ) : <EmptyState title="Attribution unavailable">{r.explanation_note ?? "No explanation was returned."}</EmptyState>}
            </Section>

            <Section title="Most similar reference molecules" aside="Tanimoto on circular fingerprints">
              <ul className="divide-y divide-rule text-[13.5px]">
                {r.similar.map((s) => (
                  <li key={s.smiles} className="grid gap-x-4 gap-y-1 py-2.5 sm:grid-cols-[4rem_minmax(0,1fr)]">
                    <span className="num font-mono text-[13px] font-medium">{fmt(s.tanimoto, 2)}</span>
                    <div className="min-w-0"><p className="mono truncate text-[12.5px]" title={s.smiles}>{s.smiles}</p><p className="mt-0.5 flex flex-wrap gap-1">{s.odor_annotations.slice(0, 7).map((a) => <Chip key={a}>{a}</Chip>)}</p></div>
                  </li>
                ))}
              </ul>
              <Caveat>Structural similarity does not guarantee similar smell.</Caveat>
            </Section>
          </div>
        </div>
      )}
    </>
  );
}
