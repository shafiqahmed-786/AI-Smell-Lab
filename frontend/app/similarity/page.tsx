"use client";
import { useEffect, useState, type FormEvent } from "react";
import { Button, Checkbox, Chip, Field, Input, Select } from "@/components/ui/controls";
import { EmptyState, ErrorState, Notice, SkeletonBlock } from "@/components/ui/feedback";
import { PageHeader, Section } from "@/components/ui/structure";
import { useRun } from "@/hooks/useAsync";
import { api, ApiRequestError } from "@/lib/api";
import { EXAMPLES } from "@/lib/examples";
import { fmt } from "@/lib/formatting";
import { validateSmiles } from "@/lib/validation";
import type { SimilarityResponse } from "@/lib/types";

export default function SimilarityPage() {
  const [smiles, setSmiles] = useState("CC(C)CCOC(C)=O");
  const [k, setK] = useState(8);
  const [exclude, setExclude] = useState(false);
  const [touched, setTouched] = useState(false);
  const [res, setRes] = useState<SimilarityResponse | null>(null);
  const run = useRun((signal, s: string, kk: number, ex: boolean) => api.similarity({ smiles: s, k: kk, exclude_exact: ex }, { signal }));
  const clientError = touched ? validateSmiles(smiles) : null;
  const serverError = run.error instanceof ApiRequestError && run.error.code === "invalid_smiles" ? run.error.message : null;

  const search = async (s = smiles, kk = k, ex = exclude) => {
    setTouched(true);
    if (validateSmiles(s)) return;
    const r = await run.run(s.trim(), kk, ex);
    if (r) setRes(r);
  };
  useEffect(() => { void search(); // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  const submit = (e: FormEvent) => { e.preventDefault(); void search(); };

  return (
    <>
      <PageHeader eyebrow="Experiment · 05" title="Molecular Similarity" description="Find the reference molecules whose circular fingerprints most resemble a query structure, with their annotated odor descriptors." />
      <form onSubmit={submit} noValidate className="mb-8 grid gap-4 border-b border-rule pb-8 lg:grid-cols-12">
        <div className="lg:col-span-5"><Field label="Query SMILES" htmlFor="q" error={clientError ?? serverError}><Input id="q" mono spellCheck={false} value={smiles} onChange={(e) => setSmiles(e.target.value)} onBlur={() => setTouched(true)} data-testid="similarity-input" /></Field></div>
        <div className="lg:col-span-2"><Field label="Neighbours" htmlFor="k"><Select id="k" value={String(k)} onChange={(e) => setK(Number(e.target.value))}>{[5, 8, 12, 20].map((n) => <option key={n} value={n}>{n}</option>)}</Select></Field></div>
        <div className="flex items-end lg:col-span-3"><Checkbox checked={exclude} onChange={setExclude}>Exclude exact matches</Checkbox></div>
        <div className="flex items-end gap-2 lg:col-span-2">
          <Button type="submit" variant="primary" className="w-full" loading={run.loading} icon="search" data-testid="similarity-run">Search</Button>
        </div>
        <div className="flex flex-wrap gap-1.5 lg:col-span-12">{EXAMPLES.slice(0, 5).map(([n, s]) => <button type="button" key={n} onClick={() => { setSmiles(s); void search(s); }} className="rounded-sm border border-rule2 px-2 py-1 text-[12.5px] text-ink2 hover:bg-surface2 hover:text-ink">{n}</button>)}</div>
      </form>

      {run.error && !serverError && <ErrorState error={run.error} onRetry={() => search()} />}
      {!res && !run.error && <SkeletonBlock lines={8} />}
      {res && (
        <div className="grid gap-x-12 gap-y-8 lg:grid-cols-12" data-testid="similarity-result">
          <Section title={`${res.results.length} nearest reference molecules`} aside="Tanimoto similarity" className="lg:col-span-8">
            {res.results.length === 0 ? <EmptyState title="No neighbours">Nothing was returned for this query.</EmptyState> : (
              <ol className="divide-y divide-rule">
                {res.results.map((r, i) => (
                  <li key={r.smiles} className="grid gap-x-5 gap-y-1.5 py-3 sm:grid-cols-[2rem_minmax(0,1fr)_9rem]">
                    <span className="num font-mono text-[12.5px] text-ink3">{i + 1}</span>
                    <div className="min-w-0">
                      <p className="mono truncate text-[13.5px]" title={r.smiles}>{r.smiles}</p>
                      <p className="mt-0.5 text-[12.5px] text-ink2"><span className="mono">{r.formula}</span> · {fmt(r.mol_weight, 2)} g/mol</p>
                      <p className="mt-1.5 flex flex-wrap gap-1">{r.odor_annotations.length ? r.odor_annotations.map((a) => <Chip key={a}>{a}</Chip>) : <span className="text-[12.5px] text-ink3">no annotations</span>}</p>
                    </div>
                    <div className="sm:text-right">
                      <p className="num font-mono text-[15px] font-medium">{fmt(r.tanimoto, 3)}</p>
                      <div className="mt-1 h-[6px] rounded-[1px] bg-surface2"><div className="h-full rounded-[1px] bg-[var(--c1)] transition-[width] duration-500" style={{ width: `${r.tanimoto * 100}%` }} /></div>
                    </div>
                  </li>
                ))}
              </ol>
            )}
          </Section>
          <div className="lg:col-span-4"><Notice title="Read with care">{res.caveat}</Notice></div>
        </div>
      )}
    </>
  );
}
