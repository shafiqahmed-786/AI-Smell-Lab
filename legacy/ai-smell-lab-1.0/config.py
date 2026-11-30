"""Central configuration for AI Smell Lab. No scattered hard-coded paths/seeds."""
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
DATA_DIR = PROJECT_ROOT / "data"
RAW_DATA = DATA_DIR / "raw" / "curated_GS_LF_merged_4983.csv"
PROCESSED_DIR = DATA_DIR / "processed"
PROCESSED_CSV = PROCESSED_DIR / "cleaned_molecules.csv"
PROCESSED_FEATURES = PROCESSED_DIR / "features.npz"
DATA_QUALITY_REPORT = PROCESSED_DIR / "data_quality_report.json"
METADATA_JSON = DATA_DIR / "metadata.json"
SAMPLES_JSON = PROJECT_ROOT / "samples.json"
MODELS_DIR = PROJECT_ROOT / "models"
SMELL_MODEL_DIR = MODELS_DIR / "smell_model"
SMELL_MODEL_JOBLIB = SMELL_MODEL_DIR / "smell_baseline.joblib"
SMELL_LABELS_JSON = SMELL_MODEL_DIR / "labels.json"
SMELL_METADATA_JSON = SMELL_MODEL_DIR / "metadata.json"
NOSE_MODEL = MODELS_DIR / "nose_classifier.joblib"
NOSE_METADATA = MODELS_DIR / "nose_metadata.json"

RANDOM_SEED = 42
N_SENSORS = 8
N_SNIFFS_PER_CLASS = 200
SAMPLE_LABELS = ["Coffee", "Vanilla", "Mint", "Lemon", "Banana", "Wood Smoke"]
FINGERPRINT_BITS = 2048
FINGERPRINT_RADIUS = 2
# OpenPOM-dataset-based baseline — NOT the original OpenPOM MPNN (see docs/LIMITATIONS.md)
MODEL_TYPE = "OpenPOM-dataset-based baseline (Morgan fingerprint + LogisticRegression)"
MODEL_TYPE_SHORT = "OpenPOM-dataset baseline"
SIMULATOR_VERSION = "1.0.0"
DATASET_SOURCE_URL = "https://github.com/BioMachineLearning/openpom"
DATASET_RAW_URL = "https://raw.githubusercontent.com/BioMachineLearning/openpom/main/openpom/data/curated_datasets/curated_GS_LF_merged_4983.csv"
DATASET_SHA256 = "0c18b6e9f0f99b772203ba4da30a96b3d60db700349376cbafe23512a9baa704"
EXPECTED_ROWS = 4983
EXPECTED_LABELS = 138
