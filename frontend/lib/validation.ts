import { z } from "zod";

export const SMILES_MAX = 400;

export const smilesSchema = z
  .string()
  .trim()
  .min(1, "Enter a SMILES string.")
  .max(SMILES_MAX, `SMILES must be at most ${SMILES_MAX} characters.`)
  .regex(/^\S+$/, "A SMILES string cannot contain spaces.")
  .regex(/^[A-Za-z0-9@+\-\[\]\(\)\\/=#$:.%*~]+$/, "Unsupported character in SMILES.");

/** Returns an error message, or null when the SMILES passes client-side checks (the server remains the authority). */
export function validateSmiles(value: string): string | null {
  const r = smilesSchema.safeParse(value);
  return r.success ? null : (r.error.issues[0]?.message ?? "Invalid SMILES.");
}

export const componentSchema = z.object({
  name: z.string().trim().max(40, "Name must be at most 40 characters."),
  smiles: smilesSchema,
  weight: z.number().finite().min(0, "Weight must be zero or positive."),
});

export const mixtureSchema = z
  .array(componentSchema)
  .min(1, "Add at least one component.")
  .max(12, "At most 12 components.")
  .refine((c) => c.some((x) => x.weight > 0), "At least one weight must be positive.");

export function validateMixture(components: Array<{ name: string; smiles: string; weight: number }>): string | null {
  const r = mixtureSchema.safeParse(components);
  if (r.success) return null;
  const issue = r.error.issues[0];
  const where = issue && typeof issue.path[0] === "number" ? `Component ${issue.path[0] + 1}: ` : "";
  return `${where}${issue?.message ?? "Invalid mixture."}`;
}

export const seedSchema = z.number().int("Seed must be an integer.").min(0, "Seed must be ≥ 0.").max(1_000_000, "Seed must be ≤ 1,000,000.");
export function validateSeed(v: number): string | null {
  const r = seedSchema.safeParse(v);
  return r.success ? null : (r.error.issues[0]?.message ?? "Invalid seed.");
}

export const MAX_UPLOAD_BYTES = 10 * 1024 * 1024;
export function validateCsvFile(f: { name: string; size: number }): string | null {
  if (!/\.csv$/i.test(f.name)) return "Choose a .csv file.";
  if (f.size === 0) return "The file is empty.";
  if (f.size > MAX_UPLOAD_BYTES) return "The file is larger than the 10 MB limit.";
  return null;
}

/** Mirrors smell_lab.config.MAX_BATCH_ROWS (the API enforces it; this is only for the hint text). */
export const MAX_BATCH_ROWS = 5000;
