/** Response types for /api/v1 (mirrors api/services.py). Hand-maintained; see docs/API.md. */

export type ValueKind = "calibrated_probability" | "model_score";
export interface RankedLabel { rank: number; label: string; value: number; pooled_calibration: boolean }
export interface ValueNote { value_kind: ValueKind; calibration_note: string; n_pooled_labels: number }

export interface Health {
  status: "ok" | "degraded"; api_version: string; uptime_s: number; model_version: string;
  components: Record<string, { loaded: boolean; error: string | null }>;
  artifacts: Record<string, boolean>;
}

export interface Overview {
  dataset: { molecules: number; descriptors: number; sha256: string | null; multi_component: number | null; inorganic: number | null; labels_under_50_positives: number | null };
  molecular_model: {
    name: string; version: string; featurizer: string; feature_set: string; trained_on: string; value_kind: ValueKind;
    scaffold_test: { roc_auc_macro: number; roc_auc_micro: number; ap_macro: number; ap_micro: number; ci95: Record<string, [number, number]> };
    random_test: { roc_auc_macro: number; ap_macro: number } | null;
    v1_published: { roc_auc_macro: number | null; roc_auc_micro: number | null; ap_macro_subsampled: number | null } | null;
    calibration: { aggregate_pass: boolean; ece: number; brier: number; n_pooled_labels: number };
  };
  enose: { classifier: string; mode: string; validation_macro_f1: number; standard_accuracy: number | null; worst_scenario: string | null; worst_accuracy: number | null; classes: string[]; simulation_notice: string };
  engines: { molecular: string; enose: string };
  honesty: string[];
  model_status: Record<string, string>;
  api_version: string;
}

export interface SampleComponent { name: string; smiles: string; weight: number }
export interface Sample { name: string; n_components: number; components: SampleComponent[] }
export interface SamplesResponse { samples: Sample[]; simulation_notice: string }

export interface SensorChannel { id: string; role: string; value: number; saturated?: boolean }
export interface EnoseVerdict {
  prediction: string; forced_choice: string; confidence_score: number; novelty_score: number; rejected: boolean;
  class_scores: Array<{ label: string; score: number }>; thresholds: { target_frr_on_validation: number; tau_conf: number; tau_nov: number }; note: string;
}
export interface ComponentPrediction { name: string; smiles: string; weight: number; top: RankedLabel[] }
export interface SniffResponse {
  sample: string; seed: number; sniffs: number; status: "simulation"; simulation_notice: string;
  sensor: { channels: SensorChannel[]; humidity_measured: number };
  enose: EnoseVerdict;
  molecular: ValueNote & { top: RankedLabel[]; components: ComponentPrediction[]; caveat: string; separation_note: string };
}

export interface MoleculeGraph { atoms: Array<{ i: number; symbol: string; aromatic: boolean; charge: number; h: number }>; bonds: Array<[number, number, number]> }
export interface SimilarHit { smiles: string; tanimoto: number; formula: string; mol_weight: number; odor_annotations: string[] }
export interface Explanation {
  label: string; source: string; fidelity_mean_spearman: number;
  bits: Array<{ bit: number; contribution: number; environments: string[] }>; atoms: Record<string, number>;
  disclaimer: { model_attribution: string; chemical_interpretation: string; experimental_evidence: string };
}
export interface MoleculePrediction extends ValueNote {
  smiles: string; valid: true;
  properties: { formula: string; mol_weight: number; heavy_atoms: number; rings: number; aromatic_rings: number; functional_groups: Record<string, number> };
  predictions: RankedLabel[]; n_descriptors: number; graph: MoleculeGraph; structure_svg: string | null; structure_note: string;
  explanation: Explanation | null; explanation_note: string | null; similar: SimilarHit[];
  in_reference_set: boolean; reference_annotations: string[]; caveats: string[];
}
export interface SimilarityResponse { query: string; k: number; results: SimilarHit[]; caveat: string }

export interface BatchRow { row: number; smiles: string; valid: boolean; error: string; formula?: string; mol_weight?: number; [k: string]: string | number | boolean | null | undefined }
export interface BatchResponse {
  summary: { n_rows: number; n_valid: number; n_invalid: number; invalid_rows: Array<{ row: number; smiles: string; error: string }>; value_kind: ValueKind; model_version: string; featurizer: string; note: string };
  columns_in_preview: string[]; rows: BatchRow[]; rows_total: number; preview_limit: number; csv: string;
  top1_distribution: Array<{ label: string; count: number }>; limits: { max_bytes: number; max_rows: number }; stored: false;
}

export interface MixtureComponentIn { name: string; smiles: string; weight: number }
export interface MixtureResponse extends ValueNote {
  components: Array<MixtureComponentIn & { normalized_weight: number; top: RankedLabel[]; profile: Record<string, number> }>;
  weights: number[]; top: RankedLabel[]; caveat: string; weight_note: string;
  sensor: { status: "simulation"; simulation_notice: string; n_readings: number; sniffs: number; mean: number[]; std: number[]; verdicts: Array<{ label: string; count: number }>; roles: string[] };
  sweep: Array<{ weight_b: number; top: Array<{ label: string; value: number }> }> | null; sweep_between: [string, string] | null;
  sweep_matrix: { weights_b: number[]; labels: string[]; values: number[][] } | null;
}

export interface OdorMap {
  n: number; x: number[]; y: number[]; cluster: number[]; smiles: string[]; top_labels: string[]; n_labels: number[]; warning: string;
  summary: {
    method: string; umap: string; explained_variance_ratio_pc1_pc2: [number, number]; explained_variance_ratio_first20_total: number; n_clusters: number;
    clusters: Array<{ cluster: number; size: number; "enriched_descriptors_(label,lift,count)": Array<[string, number, number]> }>;
    spearman_2d_distance_vs_label_jaccard: number; spearman_20d_distance_vs_label_jaccard: number; "spearman_tanimoto_vs_label_jaccard_(first_5000_pairs)": number; interpretation: string;
  };
}

export interface EnoseSimulation {
  sample: string; condition: string; condition_label: string; sniffs: number; n_obs: number; seed: number; status: "simulation"; simulation_notice: string;
  forced_choice_accuracy: number; abstention_rate: number; distribution: Array<{ label: string; count: number }>;
  sensor: { mean: number[]; std: number[]; roles: string[]; humidity_mean: number }; conditions: Array<{ id: string; label: string }>;
}
export interface ScenarioCell { accuracy?: number; macro_f1?: number; balanced_accuracy?: number; ci95?: [number, number]; correct_rejection_rate?: number | null; false_acceptance_rate?: number | null; unknown_scenario?: boolean }
export interface EnoseResults {
  selected: { classifier: string; uses_humidity_reading: boolean; regime: string; selection_rule: string };
  confusion_matrix: { labels: string[]; matrix: number[][] };
  sniff_averaging: Record<string, { accuracy: number; macro_f1: number }>;
  scenario_descriptions: Record<string, string>;
  rows: Array<{ regime: string; classifier: string; val_macro_f1: number; scenarios: Record<string, ScenarioCell> }>;
  simulation_notice: string;
}

export interface ResearchConfig {
  split: string; feature_set: string; model: string; val_ap_macro: number; roc_auc_macro: number; roc_auc_micro: number; ap_macro: number; ap_micro: number;
  ci95: Record<string, [number, number]>; f1_micro: number; hit_at_1: number; hit_at_5: number; fit_seconds: number;
}
export interface ReliabilityBin { bin: string; n: number; mean_predicted: number; observed_rate: number }
export interface Research {
  selected: { split: string; feature_set: string; model: string; params: Record<string, unknown> }; selection_rule: string;
  configs: ResearchConfig[];
  stability: Array<{ seed: number; split: string; feature_set: string; model: string; roc_auc_macro: number; ap_macro: number }>;
  v1_protocol_reference: { roc_auc_macro: number; roc_auc_micro: number; ap_macro: number; note: string };
  v1_published: { roc_auc_macro: number | null; roc_auc_micro: number | null; ap_macro_subsampled: number | null; n_test: number | null; nose_accuracy: number | null; nose_macro_f1: number | null };
  splits: Record<string, { n_train: number; n_val: number; n_test: number; test_molecules_whose_group_is_in_train_fraction: number; labels_with_zero_test_positives: string[]; strategy: string }>;
  calibration: { report: Record<string, number> | null; raw_report: Record<string, number> | null; raw_output_kind: string | null; reliability: { platt: ReliabilityBin[]; raw_output: ReliabilityBin[] } | null; caveat: string | null; n_pooled: number | null; aggregate_pass: boolean | null };
  per_label: Array<{ label: string; support_pos: number; support_neg: number; roc_auc: number | null; average_precision: number | null; status: string; calibration_mode?: string }>;
  dataset_audit: Record<string, unknown>; odor_map: Record<string, unknown>; enose: EnoseResults;
  manifests: { molecular: Record<string, unknown> | null; enose: Record<string, unknown> | null };
  bundle: { path: string; sha256: string; bytes: number };
}

export interface HardwareStatus {
  pyserial: { installed: boolean; detail: string | null }; ports: Array<{ device: string; description: string }>;
  device_connected: boolean; connection_note: string; hardware_validated: boolean; heater_profile_c: number[]; gas_range_ohm: number[];
  acquisition: { baud: number; heater_ms_firmware_default: number; protocol: string; firmware: string };
  readiness: {
    real_classification_enabled: boolean; blocking_reasons: string[];
    dataset: { hardware_rows: number; valid_rows: number; classes: Record<string, number>; sessions_per_class: Record<string, number>; distinct_days: string[]; simulated_device_sessions_ignored: number };
    thresholds: { min_classes: number; min_valid_cycles_per_class: number; min_sessions_per_class: number; min_distinct_days: number; min_valid_fraction: number };
  };
  representation_note: string;
}
export interface DryRun {
  mode: "simulated_device"; counts_as_real_data: false; complete: boolean; firmware: string; device: string; note: string;
  counters: Record<string, number>;
  rows: Array<{ cycle: string; device_ms: string; seq: string; temperature_c: string; humidity_pct: string; pressure_hpa: string; gas_200c_ohm: string; gas_250c_ohm: string; gas_300c_ohm: string; gas_350c_ohm: string; valid: string; issues: string }>;
}
export interface HistoryEntry { utc: string; kind: string; model_version: string; config: Record<string, unknown>; summary: Record<string, unknown> }
export interface HistoryResponse { entries: HistoryEntry[]; limit: number; store: string }
