from rlapi import narrative


def _facts():
    return {"total_scored": 500, "clients": 3, "open_alerts": 2, "auc": 0.81, "baseline_auc": 0.86,
            "di_gender": 0.73, "di_age": 0.91, "approval_rate": 62.5, "score_psi": 0.18,
            "top": [{"type": "FAIRNESS", "severity": "HIGH", "message": "Approval ratio by gender is 0.73."}]}


def test_template_is_self_grounded():
    f = _facts()
    text, source, rejected = narrative.generate(f, llm_fn=lambda _f: None)
    assert source == "template" and rejected == []
    assert narrative.grounding_check(text, f) == []


def test_hallucinated_llm_output_is_rejected():
    f = _facts()
    text, source, rejected = narrative.generate(f, llm_fn=lambda _f: "AUC collapsed to 0.12 across 9999 clients.")
    assert "rejected" in source and rejected
    assert narrative.grounding_check(text, f) == []  # falls back to grounded template
