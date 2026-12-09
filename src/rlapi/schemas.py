"""Pydantic request/response models: this is the API's public contract."""
from typing import Literal, Optional

from pydantic import BaseModel, Field


class ApplicationIn(BaseModel):
    income: float = Field(..., gt=0, description="Annual income")
    credit_score: float = Field(..., ge=300, le=900)
    loan_amount: float = Field(..., gt=0)
    employment_years: float = Field(..., ge=0, le=60)
    dti: float = Field(..., ge=0, le=3, description="Debt-to-income ratio")
    num_delinquencies: int = Field(..., ge=0)
    region: Literal["North", "South", "East", "West", "Central"]
    loan_purpose: Literal["home", "auto", "education", "personal", "business"]
    gender: Literal["F", "M"]
    age_group: Literal["<30", "30-49", "50+"]
    application_id: Optional[str] = None


class ScoreOut(BaseModel):
    application_id: str
    predicted_default_probability: float
    decision: Literal["approve", "deny"]
    cutoff: float


class OutcomeIn(BaseModel):
    defaulted: bool


class AlertOut(BaseModel):
    type: str
    severity: str
    value: float
    threshold: float
    message: str
    ts: float


class MetricsOut(BaseModel):
    n: int
    n_labeled: int
    auc: Optional[float]
    ece: Optional[float]
    baseline_auc: float
    score_psi: float
    max_feature: Optional[str]
    max_feature_psi: float
    missing_max: float
    di_gender: float
    di_age: float
    approval_rate: float
