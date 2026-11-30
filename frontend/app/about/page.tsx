"use client";
import type { ReactNode } from "react";
import Link from "next/link";
import { Notice } from "@/components/ui/feedback";
import { PageHeader } from "@/components/ui/structure";
import { useAsync } from "@/hooks/useAsync";
import { api } from "@/lib/api";
import { fmt, fmtInt } from "@/lib/formatting";

const TOC: Array<[string, string]> = [["purpose", "Purpose"], ["engines", "Two engines"], ["dataset", "Dataset"], ["method", "Methodology"], ["limits", "Scientific limitations"], ["sim", "Simulation limitations"], ["hardware", "Hardware status"], ["refs", "References"], ["license", "Licensing"]];

function Block({ id, title, children }: { id: string; title: string; children: ReactNode }) {
  return <section id={id} className="scroll-mt-20 border-t border-rule2 pt-4"><h2 className="eyebrow !text-ink">{title}</h2><div className="measure mt-3 space-y-3 text-[14.5px] leading-relaxed text-ink2 [&_b]:font-medium [&_b]:text-ink [&_li]:ml-4 [&_li]:list-disc [&_ul]:space-y-1.5">{children}</div></section>;
}

export default function AboutPage() {
  const { data: o } = useAsync((signal) => api.overview({ signal }), []);
  const m = o?.molecular_model;
  return (
    <>
      <PageHeader eyebrow="Research" title="About & Limitations" description="What this project is, how it was evaluated, and — just as important — what it cannot tell you." />
      <div className="grid gap-x-14 gap-y-10 lg:grid-cols-12">
        <nav aria-label="On this page" className="lg:col-span-3 lg:sticky lg:top-20 lg:self-start"><p className="eyebrow mb-2">On this page</p><ul className="space-y-1 text-[13.5px]">{TOC.map(([id, l]) => <li key={id}><a href={`#${id}`} className="text-ink2 hover:text-ink">{l}</a></li>)}</ul></nav>
        <div className="space-y-9 lg:col-span-9">
          <Block id="purpose" title="Project purpose">
            <p>AI Smell Lab explores how molecular structure relates to odor descriptors, and how an electronic-nose pipeline behaves under realistic nuisance variation. It is a research and portfolio project, not a product for fragrance, safety or regulatory decisions.</p>
          </Block>
          <Block id="engines" title="Two independent engines">
            <p><b>Molecular engine.</b> Parses a SMILES string with a built-in toolkit, builds an ECFP-style circular fingerprint (radius 2, 2,048 bits) plus graph descriptors, and ranks {o?.dataset.descriptors ?? 138} odor descriptors with a {m ? <b>{m.name}</b> : "model"} chosen on validation data. It is a lightweight fingerprint baseline — <b>not</b> the OpenPOM message-passing network.</p>
            <p><b>Electronic-nose engine.</b> Simulates eight sensor channels for six preset recipes under variation in concentration, mixture ratio, humidity, device gain, drift and noise, classifies the result, and abstains when confidence is low or the reading looks novel.</p>
            <p>The two engines are separate: the sensor classifier never sees molecular predictions, and the molecular model never sees sensor data. All computation happens in the Python backend; this interface only renders what the API returns.</p>
          </Block>
          <Block id="dataset" title="Dataset background">
            <p>{o ? fmtInt(o.dataset.molecules) : "4,983"} molecules with {o?.dataset.descriptors ?? 138} binary odor-descriptor labels from the curated OpenPOM dataset, which combines GoodScents and Leffingwell annotations. Labels are expert descriptors, not measured intensities or thresholds. The data include {o?.dataset.multi_component ?? "—"} multi-component structures and {o?.dataset.inorganic ?? "—"} structures with metals or other inorganic atoms; they are kept and reported, not hidden. {o?.dataset.labels_under_50_positives ?? "—"} descriptors have fewer than 50 positive examples.</p>
          </Block>
          <Block id="method" title="Methodology">
            <ul>
              <li><b>Splits.</b> Random and scaffold-grouped 70/15/15 splits, reported separately. Scaffold splitting keeps whole structural families out of training.</li>
              <li><b>Selection.</b> The deployed configuration was chosen by validation macro average precision; the test split was used once per configuration.</li>
              <li><b>Calibration.</b> Platt scaling on validation data. Outputs are called probabilities only if an aggregate rule passes{m ? ` (currently: ${m.calibration.aggregate_pass ? "passed" : "not passed"}; ECE ${fmt(m.calibration.ece, 4)})` : ""}; rare descriptors use a pooled calibrator and are marked †.</li>
              <li><b>Uncertainty.</b> Intervals are half-sample (delete-d jackknife) 95% intervals and ignore scaffold clustering, so they are somewhat optimistic.</li>
            </ul>
          </Block>
          <Block id="limits" title="Scientific limitations">
            <ul>
              <li>Generalisation to new chemistry is weaker than a random split suggests (see Research → Random vs scaffold).</li>
              <li>Rare descriptors are weakly learned; per-label tables list support and undefined cases.</li>
              <li>Predictions for molecules that appear in the reference set are in-sample, and the interface says so.</li>
              <li>Mixture predictions are a weighted average of single-molecule predictions; real mixtures are non-linear.</li>
              <li>Attribution describes the model (or a linear surrogate of limited fidelity), not causal chemistry. Structural similarity and map proximity do not guarantee similar smell.</li>
            </ul>
          </Block>
          <Block id="sim" title="Simulation limitations">
            <Notice kind="sim" title="Simulation">All sensor data in this application is synthetic.</Notice>
            <ul>
              <li>Nuisance parameters are assumed values; the simulator is not a physical model of a BME688 or any validated sensor.</li>
              <li>A classifier trained on narrow conditions collapses under realistic variation; domain randomisation helps within the simulator but is bounded by what the simulator varies.</li>
              <li>Abstention catches only a minority of unknown inputs in held-out simulated tests. Unknown-class results are simulated, not experimentally validated.</li>
            </ul>
          </Block>
          <Block id="hardware" title="Hardware status">
            <p>The BME688 + ESP32 acquisition path (firmware v2, CRC-checked protocol, fault-tolerant recorder) has been exercised only against a simulated device and fake serial ports. It has <b>not</b> been validated on physical hardware. A BME688 heater sweep yields four time-multiplexed readings from one sensing element, not eight independent channels. See the <Link href="/hardware" className="text-accent underline underline-offset-2">Hardware Lab</Link>.</p>
          </Block>
          <Block id="refs" title="Research references">
            <p className="text-[13px]">Verify details before citing.</p>
            <ul>
              <li>Lee et al., <i>A principal odor map unifies diverse tasks in olfactory perception</i>, Science 381 (2023). OpenPOM: github.com/BioMachineLearning/openpom</li>
              <li>Rogers &amp; Hahn, <i>Extended-connectivity fingerprints</i>, J. Chem. Inf. Model. 50 (2010).</li>
              <li>Bemis &amp; Murcko, <i>The properties of known drugs. 1. Molecular frameworks</i>, J. Med. Chem. 39 (1996).</li>
              <li>Platt (1999), <i>Probabilistic outputs for support vector machines</i>; Niculescu-Mizil &amp; Caruana (2005), <i>Predicting good probabilities with supervised learning</i>.</li>
            </ul>
          </Block>
          <Block id="license" title="Licensing">
            <p>Code: MIT (proposed by the build — confirm before publishing). Data: derived from OpenPOM, GoodScents and Leffingwell sources; check upstream terms before redistributing the dataset. This licence statement does not cover the data file.</p>
          </Block>
        </div>
      </div>
    </>
  );
}
