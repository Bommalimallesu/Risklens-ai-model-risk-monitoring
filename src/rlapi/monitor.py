"""Rolling-window monitoring: drift (PSI), calibration (ECE), fairness (four-fifths), performance."""
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from .config import CAT, NUM, TH


def psi_numeric(ref, cur, bins=10):
    ref, cur = pd.Series(ref).dropna(), pd.Series(cur).dropna()
    if len(ref) < 5 or len(cur) < 5:
        return 0.0
    edges = np.unique(np.quantile(ref, np.linspace(0, 1, bins + 1)))
    if len(edges) < 2:
        return 0.0
    edges[0], edges[-1] = -np.inf, np.inf
    a = np.clip(np.histogram(ref, edges)[0] / len(ref), 1e-4, None)
    b = np.clip(np.histogram(cur, edges)[0] / len(cur), 1e-4, None)
    return float(np.sum((b - a) * np.log(b / a)))


def psi_categorical(ref, cur):
    cats = sorted(set(ref.dropna()) | set(cur.dropna()))
    if not cats:
        return 0.0
    a = ref.value_counts(normalize=True).reindex(cats).fillna(0).clip(lower=1e-4)
    b = cur.value_counts(normalize=True).reindex(cats).fillna(0).clip(lower=1e-4)
    return float(((b - a) * np.log(b / a)).sum())


def ece(y, p, bins=10):
    if len(y) < 5:
        return 0.0
    d = pd.DataFrame({"y": np.asarray(y, dtype=float), "p": np.asarray(p, dtype=float)})
    d["b"] = pd.cut(d["p"], np.linspace(0, 1, bins + 1), include_lowest=True)
    g = d.groupby("b", observed=True).agg(n=("y", "size"), y=("y", "mean"), p=("p", "mean"))
    return float((g["n"] / g["n"].sum() * (g["y"] - g["p"]).abs()).sum())


def disparate_impact(approved, groups):
    rates = pd.Series(approved).groupby(pd.Series(groups)).mean()
    return float(rates.min() / rates.max()) if len(rates) and rates.max() > 0 else 1.0


def compute_metrics(window_df, ref_df, baseline_auc):
    """window_df: recent scored applications (DataFrame with features, pred, approved,
    gender, age_group, and optionally default for labeled rows)."""
    out = {"n": int(len(window_df)), "n_labeled": int(window_df["default"].notna().sum())}
    fp = {}
    for f in NUM:
        fp[f] = psi_numeric(ref_df[f], window_df[f])
    for f in CAT:
        fp[f] = psi_categorical(ref_df[f], window_df[f])
    worst = max(fp, key=fp.get) if fp else None
    out["feature_psi"] = fp
    out["max_feature"] = worst
    out["max_feature_psi"] = float(fp[worst]) if worst else 0.0
    out["score_psi"] = psi_numeric(ref_df.attrs.get("cal_scores", pd.Series(dtype=float)), window_df["pred"])

    miss = window_df[NUM].isna().mean()
    out["missing_field"] = str(miss.idxmax()) if len(miss) else None
    out["missing_max"] = float(miss.max()) if len(miss) else 0.0

    labeled = window_df.dropna(subset=["default"])
    if len(labeled) >= 10 and labeled["default"].nunique() == 2:
        out["auc"] = float(roc_auc_score(labeled["default"], labeled["pred"]))
        out["ece"] = ece(labeled["default"], labeled["pred"])
        out["observed_default"] = float(labeled["default"].mean())
    else:
        out["auc"], out["ece"], out["observed_default"] = None, None, None
    out["mean_pred"] = float(window_df["pred"].mean())
    out["approval_rate"] = float(window_df["approved"].mean())
    out["di_gender"] = disparate_impact(window_df["approved"], window_df["gender"])
    out["di_age"] = disparate_impact(window_df["approved"], window_df["age_group"])
    out["baseline_auc"] = baseline_auc
    return out


def evaluate_alerts(m):
    alerts = []

    def add(typ, sev, value, threshold, msg):
        alerts.append({"type": typ, "severity": sev, "value": round(float(value), 4),
                       "threshold": threshold, "message": msg})

    if m["missing_max"] > TH["missing"]:
        add("DATA_QUALITY", "HIGH" if m["missing_max"] > 0.10 else "MEDIUM", m["missing_max"], TH["missing"],
            f"{m['missing_field']} is {m['missing_max']:.1%} missing in the current window.")
    drift = max(m["score_psi"], m["max_feature_psi"])
    if drift >= TH["psi_warn"]:
        add("DRIFT", "HIGH" if drift >= TH["psi_fail"] else "MEDIUM", drift, TH["psi_warn"],
            f"Population shift detected: score PSI {m['score_psi']:.2f}, worst feature "
            f"'{m['max_feature']}' PSI {m['max_feature_psi']:.2f}.")
    if m["auc"] is not None:
        drop = m["baseline_auc"] - m["auc"]
        if drop > TH["auc_drop"]:
            add("PERFORMANCE", "HIGH", drop, TH["auc_drop"],
                f"Live AUC {m['auc']:.3f} is {drop:.3f} below baseline {m['baseline_auc']:.3f}.")
        if m["ece"] is not None and m["ece"] > TH["ece"]:
            add("CALIBRATION", "HIGH" if m["ece"] > 2 * TH["ece"] else "MEDIUM", m["ece"], TH["ece"],
                f"Predicted default rate {m['mean_pred']:.3f} vs observed {m['observed_default']:.3f} "
                f"(ECE {m['ece']:.3f}).")
    di = min(m["di_gender"], m["di_age"])
    if di < TH["di"]:
        grp = "gender" if m["di_gender"] <= m["di_age"] else "age group"
        add("FAIRNESS", "CRITICAL" if di < 0.7 else "HIGH", di, TH["di"],
            f"Approval ratio by {grp} is {di:.2f}, below the {TH['di']} four-fifths guide.")
    return alerts
