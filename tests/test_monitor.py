import numpy as np
import pandas as pd

from rlapi import monitor


def test_psi_identical_is_zero_and_shift_is_detected():
    x = pd.Series(np.random.default_rng(0).normal(size=3000))
    assert monitor.psi_numeric(x, x) < 1e-6
    assert monitor.psi_numeric(x, x + 2) > 0.25


def test_disparate_impact():
    approved = [1, 1, 1, 1, 0, 0, 0, 0, 1, 0]
    groups = ["a"] * 4 + ["b"] * 4 + ["a", "b"]
    di = monitor.disparate_impact(approved, groups)
    assert 0 <= di <= 1


def test_alerts_fire_on_bad_metrics():
    m = {"missing_max": 0.3, "missing_field": "income", "score_psi": 0.4, "max_feature_psi": 0.1,
         "max_feature": "credit_score", "auc": 0.6, "baseline_auc": 0.85, "ece": 0.1,
         "mean_pred": 0.3, "observed_default": 0.5, "di_gender": 0.6, "di_age": 0.9}
    alerts = monitor.evaluate_alerts(m)
    types = {a["type"] for a in alerts}
    assert {"DATA_QUALITY", "DRIFT", "PERFORMANCE", "CALIBRATION", "FAIRNESS"} <= types
    fa = [a for a in alerts if a["type"] == "FAIRNESS"][0]
    assert fa["severity"] == "CRITICAL"


def test_no_alerts_on_healthy_metrics():
    m = {"missing_max": 0.0, "missing_field": None, "score_psi": 0.01, "max_feature_psi": 0.01,
         "max_feature": "dti", "auc": 0.86, "baseline_auc": 0.86, "ece": 0.01,
         "mean_pred": 0.2, "observed_default": 0.2, "di_gender": 0.95, "di_age": 0.97}
    assert monitor.evaluate_alerts(m) == []
