# Dataset

## Source and attribution
- **File:** `data/raw/curated_GS_LF_merged_4983.csv` - the curated OpenPOM dataset (merge of the GoodScents and Leffingwell odor annotations), as supplied in the v1 project. SHA256 `0c18b6e9f0f99b772203ba4da30a96b3d60db700349376cbafe23512a9baa704` (verified: True).
- **Columns:** `nonStereoSMILES`, `descriptors` (original semicolon-separated annotation string) and 138 binary odor-descriptor columns. Original labels are preserved untouched.
- **Attribution/licence:** the data comes from the OpenPOM project (Open Principal Odor Map, Lee et al.), which compiles GoodScents and Leffingwell & Associates records. This project did not re-verify the upstream licence terms; **check OpenPOM, GoodScents and Leffingwell terms before redistributing the CSV publicly.** The file is included here only because it was part of the supplied archive.

## Audit (`artifacts/molecular/dataset_audit.json`)
| Check | Result |
|---|---|
| Rows / labels | 4983 / 138 |
| Label values | [0, 1] |
| Missing SMILES | 0 |
| Unparseable by the built-in parser | 0 |
| Exact duplicate SMILES | 0 |
| Duplicate molecular graphs (WL hash; not canonical-SMILES based) | 3 |
| Multi-component structures (salts etc.) | 140 |
| Structures with metal / inorganic atoms (incl. a `[He]` entry) | 110 |
| Molecules with no label | 0 |
| Labels per molecule (mean / median / max) | 4.88 / 4 / 21 |
| Rarest / most common label | chamomile (31) / fruity (1902) |
| Labels with <50 / <100 positives | 26 / 76 |
| Scaffold groups (built-in Murcko-style) | 709 (2236 acyclic molecules) |

Stereochemistry is absent from the source SMILES. Imbalance is severe: the median label has 91 positives, which is why per-label metrics are reported with support and undefined cases are listed explicitly.

## Corrections to v1 documentation
v1's `DATASET.md` stated label frequencies from "32 (bergamot) to 388 (oily)". The data show chamomile (31) to fruity (1902); v1's own `data_quality_report.json` agrees with the data. The v1 text was wrong and is superseded by this page.
