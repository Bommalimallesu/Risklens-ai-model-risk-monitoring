"""Risk appetite, model features, and rolling-window settings."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = ROOT / "outputs"
DB_PATH = OUTPUT_DIR / "risklens_api.db"

NUM = ["income", "credit_score", "loan_amount", "employment_years", "dti", "num_delinquencies"]
CAT = ["region", "loan_purpose"]
FEATURES = NUM + CAT
TARGET = "default"
PROTECTED = ["gender", "age_group"]

REF_N = 20000          # reference dataset the champion model is trained on
WINDOW_SIZE = 500       # rolling window of most-recent scored applications used for monitoring
MIN_WINDOW_FOR_METRICS = 50
MIN_LABELS_FOR_PERF = 30
CUTOFF = 0.20           # approve when predicted default probability < cutoff
SEED = 11

TH = {"missing": 0.05, "psi_warn": 0.10, "psi_fail": 0.25, "auc_drop": 0.04,
      "ece": 0.03, "di": 0.80, "subgroup_psi_gap": 0.10, "min_auc": 0.70}

RATE_LIMIT_PER_MIN = 3000  # per API key (demo default; production would tier this per client)
