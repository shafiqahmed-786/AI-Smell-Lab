# Dataset

- **File:** `data/raw/curated_GS_LF_merged_4983.csv`
- **Source:** OpenPOM repository, github.com/BioMachineLearning/openpom,
  `openpom/data/curated_datasets/curated_GS_LF_merged_4983.csv`
  (also downloadable from the raw.githubusercontent.com URL in `config.py`).
- **Paper:** Lee et al., *A Principal Odor Map Unifies Diverse Tasks in Human
  Olfactory Perception*, Science 2023, DOI 10.1126/science.ade4401.
  OpenPOM implementation: Barsainyan et al.
- **SHA256 (as copied 17 Nov 2026):**
  `0c18b6e9f0f99b772203ba4da30a96b3d60db700349376cbafe23512a9baa704`
- **Schema:** `nonStereoSMILES`, `descriptors` (semicolon-joined human labels),
  plus exactly 138 binary label columns (`alcoholic` … `woody`).
- **Validation (`scripts/validate_data.py`):** 4,983 rows, 138 labels, binary 0/1 — all checks pass.
- **Cleaning (`scripts/preprocess_data.py`):** RDKit validation of all 4,983
  SMILES → 4,983 valid, 0 invalid, 0 duplicate canonical structures removed,
  0 missing label values. The dataset was already clean; nothing was imputed.
  Label frequencies range from 32 (bergamot) to 388 (oily); full distribution
  in `data/processed/data_quality_report.json`.
- **Licence:** see the OpenPOM repository LICENSE; the dataset is a curation of
  GoodScents and Leffingwell sources — attribute those sources when reusing it.
  This project does not re-license the data.
- **Never manufactured:** if the official source is unreachable,
  `scripts/download_data.py` fails loudly instead of substituting data.
