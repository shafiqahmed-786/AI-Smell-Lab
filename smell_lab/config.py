"""Central configuration (paths, seeds, constants).  No scattered literals."""
from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT = Path(os.environ.get("SMELL_LAB_HOME", Path(__file__).resolve().parents[1]))
DATA_DIR = PROJECT_ROOT / "data"
RAW_CSV = DATA_DIR / "raw" / "curated_GS_LF_merged_4983.csv"
PROCESSED_DIR = DATA_DIR / "processed"
ARTIFACTS_DIR = PROJECT_ROOT / "artifacts"
MOL_ARTIFACTS = ARTIFACTS_DIR / "molecular"
NOSE_ARTIFACTS = ARTIFACTS_DIR / "enose"
MODELS_DIR = PROJECT_ROOT / "models"
SMELL_MODEL_DIR = MODELS_DIR / "smell_model_v2"
NOSE_MODEL_DIR = MODELS_DIR / "nose_v2"
SAMPLES_JSON = PROJECT_ROOT / "samples.json"
HISTORY_DIR = PROJECT_ROOT / "runs"          # local experiment history (no user accounts, no uploads kept)

RANDOM_SEED = 42
DATASET_SHA256 = "0c18b6e9f0f99b772203ba4da30a96b3d60db700349376cbafe23512a9baa704"
EXPECTED_ROWS, EXPECTED_LABELS = 4983, 138
SAMPLE_LABELS = ["Coffee", "Vanilla", "Mint", "Lemon", "Banana", "Wood Smoke"]
MODEL_VERSION = "2.0.0"
MAX_BATCH_ROWS = 5000
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
