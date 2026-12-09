"""Control knowledge base (original paraphrase of public risk-management frameworks)."""
KB = [
    {"id": "KB-01", "type": "DATA_QUALITY", "source": "Data governance practice",
     "title": "Upstream data fault response",
     "text": "Add schema and completeness checks at ingestion, quarantine bad batches, alert the data "
             "owner, and replay affected records once the fault is fixed."},
    {"id": "KB-02", "type": "DRIFT", "source": "NIST AI RMF (Measure, Manage)",
     "title": "Drift monitoring and retraining triggers",
     "text": "Track the population stability index for the score and every input. A value above 0.25 "
             "is a significant shift: escalate, retrain on recent labelled data, keep a rollback plan."},
    {"id": "KB-03", "type": "FAIRNESS", "source": "Four-fifths rule and NIST AI RMF",
     "title": "Adverse impact response",
     "text": "When the approval ratio between groups falls below 0.8, look for a one-group data fault "
             "or proxy variable, quarantine the affected feature, retrain with reweighing, and document "
             "the business justification for any residual gap."},
    {"id": "KB-04", "type": "PERFORMANCE", "source": "Model risk management guidance (SR 11-7 style)",
     "title": "Performance decay and revalidation",
     "text": "A sustained fall in discriminatory power requires revalidation: retrain on matured labels, "
             "benchmark against a challenger, and document what the current inputs cannot capture."},
    {"id": "KB-05", "type": "CALIBRATION", "source": "Model risk management guidance (SR 11-7 style)",
     "title": "Recalibration and decision thresholds",
     "text": "When predicted and observed default rates diverge, recalibrate with isotonic or Platt "
             "scaling and reset approval cutoffs so the approved book stays within risk appetite."},
    {"id": "KB-06", "type": "GOVERNANCE", "source": "NIST AI RMF (Govern)",
     "title": "Three lines of defence and escalation",
     "text": "First line owns the model, second line monitors independently, third line audits. Define "
             "who is paged for HIGH and CRITICAL alerts and how fast, with reporting to a senior committee."},
]
