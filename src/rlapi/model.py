"""Champion credit-risk model: gradient boosting + isotonic calibration."""
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.isotonic import IsotonicRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from .config import CAT, FEATURES, NUM, SEED, TARGET


class Scorer:
    def __init__(self, pipe, calibrator):
        self.pipe, self.calibrator = pipe, calibrator

    def predict_one(self, record: dict) -> float:
        import pandas as pd
        df = pd.DataFrame([{f: record.get(f) for f in FEATURES}])
        raw = self.pipe.predict_proba(df)[:, 1]
        return float(self.calibrator.predict(raw)[0])


def _pipe():
    pre = ColumnTransformer([
        ("num", SimpleImputer(strategy="median"), NUM),
        ("cat", OneHotEncoder(handle_unknown="ignore"), CAT)])
    return Pipeline([("pre", pre), ("clf", HistGradientBoostingClassifier(
        max_depth=4, learning_rate=0.08, max_iter=150, random_state=SEED))])


def train_champion(ref_df):
    """Train on 70%, calibrate + hold a reference distribution on the remaining 30%."""
    tr, cal = train_test_split(ref_df, test_size=0.3, random_state=SEED, stratify=ref_df[TARGET])
    pipe = _pipe().fit(tr[FEATURES], tr[TARGET])
    raw_cal = pipe.predict_proba(cal[FEATURES])[:, 1]
    iso = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0).fit(raw_cal, cal[TARGET])
    scorer = Scorer(pipe, iso)
    from sklearn.metrics import roc_auc_score
    cal_scores = iso.predict(raw_cal)
    baseline_auc = float(roc_auc_score(cal[TARGET], cal_scores))
    return scorer, cal.reset_index(drop=True), baseline_auc
