"""Synthetic reference data (to train and calibrate the champion model at startup)."""
import numpy as np
import pandas as pd

from .config import SEED

REGIONS = ["North", "South", "East", "West", "Central"]
PURPOSES = ["home", "auto", "education", "personal", "business"]


def generate(n, seed=SEED):
    rng = np.random.default_rng(seed)
    gender = rng.choice(["F", "M"], n, p=[0.44, 0.56])
    age = np.clip(rng.normal(38, 10, n), 21, 70).round()
    emp = np.clip(rng.normal(8, 4, n) - 1.0 * (gender == "F"), 0, 40)
    income = np.exp(rng.normal(12.2, 0.45, n))
    credit = np.clip(rng.normal(690, 70, n), 300, 900).round()
    loan = np.clip(income * rng.uniform(0.5, 3.0, n), 20000, None).round(-2)
    dti = np.clip(loan / (income * 5) + rng.normal(0.25, 0.08, n), 0.02, 1.2)
    delinq = rng.poisson(0.5, n)
    region = rng.choice(REGIONS, n)
    purpose = rng.choice(PURPOSES, n, p=[0.3, 0.25, 0.1, 0.25, 0.1])
    z = (-3.3 - 0.024 * (credit - 690) + 3.2 * dti + 0.72 * delinq - 0.16 * emp
         + rng.normal(0, 0.25, n))
    default = (rng.uniform(size=n) < 1 / (1 + np.exp(-z))).astype(int)
    age_group = np.where(age < 30, "<30", np.where(age < 50, "30-49", "50+"))
    return pd.DataFrame({
        "gender": gender, "age_group": age_group, "income": income.round(0),
        "credit_score": credit, "loan_amount": loan, "employment_years": emp.round(1),
        "dti": dti.round(3), "num_delinquencies": delinq, "region": region,
        "loan_purpose": purpose, "default": default})


def scenario(stage):
    """stage in [0, 1]: fraction of the way through a simulated traffic run.
    0.15-0.20 upstream data fault, 0.35-0.65 economic drift, 0.55+ pipeline bug, 0.80+ concept drift."""
    s = {"miss_income": 0.02, "drift": 0.0, "bug": False, "concept": 0.0}
    if 0.15 <= stage <= 0.20:
        s["miss_income"] = 0.22
    if stage >= 0.35:
        s["drift"] = min(1.0, (stage - 0.35) / 0.30)
    if stage >= 0.55:
        s["bug"] = True
    if stage >= 0.80:
        s["concept"] = 1.0
    return s


def generate_one(i, total, seed_offset=0):
    """One streaming application. `i` is this request's position out of `total` planned requests,
    which drives the scripted-incident stage so a long demo run tells a coherent story."""
    stage = (i / total) if total else 0.0
    sc = scenario(stage)
    rng = np.random.default_rng(seed_offset * 1_000_003 + i)
    gender = rng.choice(["F", "M"], p=[0.44, 0.56])
    age = float(np.clip(rng.normal(38, 10), 21, 70))
    emp_true = float(np.clip(rng.normal(8, 4) - (1.0 if gender == "F" else 0.0), 0, 40))
    income = float(np.exp(rng.normal(12.2 - 0.25 * sc["drift"], 0.45)))
    credit = float(np.clip(rng.normal(690 - 45 * sc["drift"], 70), 300, 900))
    loan = float(np.clip(income * rng.uniform(0.5, 3.0), 20000, None))
    dti = float(np.clip(loan / (income * 5) + rng.normal(0.25, 0.08), 0.02, 1.2))
    delinq = int(rng.poisson(0.5 + 0.6 * sc["drift"]))
    region = str(rng.choice(REGIONS))
    purpose = str(rng.choice(PURPOSES, p=[0.3, 0.25, 0.1, 0.25, 0.1]))
    z = (-3.3 - 0.024 * (credit - 690) + 3.2 * dti + 0.72 * delinq - 0.16 * emp_true
         + rng.normal(0, 0.25))
    z += sc["concept"] * (0.9 + rng.normal(0, 1.2))
    will_default = bool(rng.uniform() < 1 / (1 + np.exp(-z)))
    emp_rec = emp_true * (0.5 if (sc["bug"] and gender == "F") else 1.0)
    income_out = None if rng.uniform() < sc["miss_income"] else round(income)
    age_group = "<30" if age < 30 else ("30-49" if age < 50 else "50+")
    record = {"income": income_out if income_out is not None else round(income * 0 + 1),
              "credit_score": round(credit), "loan_amount": round(loan, -2),
              "employment_years": round(emp_rec, 1), "dti": round(dti, 3),
              "num_delinquencies": delinq, "region": region, "loan_purpose": purpose,
              "gender": gender, "age_group": age_group}
    if income_out is None:
        record["income"] = 1.0  # API requires income > 0; a real pipeline would reject/flag nulls upstream.
        record["_income_missing"] = True
    return record, will_default, stage
