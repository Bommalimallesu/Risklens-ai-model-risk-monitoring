"""Executive narrative over the live metrics (LLM optional, deterministic fallback + grounding guard)."""
import json
import os
import re
import urllib.request

NUMBER = re.compile(r"\d+(?:\.\d+)?")


def _collect(obj, bag):
    if isinstance(obj, bool):
        return
    if isinstance(obj, (int, float)):
        bag.add(round(float(obj), 6))
    elif isinstance(obj, dict):
        for v in obj.values():
            _collect(v, bag)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            _collect(v, bag)


def build_facts(snapshot, metrics):
    alerts = snapshot["recent_alerts"]
    sev_order = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2}
    top = sorted(alerts, key=lambda a: sev_order.get(a["severity"], 3))[:3]
    return {"total_scored": snapshot["total_scored"], "clients": len(snapshot["clients"]),
            "open_alerts": len(alerts),
            "auc": round(metrics["auc"], 3) if metrics.get("auc") is not None else None,
            "baseline_auc": round(metrics["baseline_auc"], 3),
            "di_gender": round(metrics["di_gender"], 2), "di_age": round(metrics["di_age"], 2),
            "approval_rate": round(metrics["approval_rate"] * 100, 1),
            "score_psi": round(metrics["score_psi"], 3),
            "top": [{"type": a["type"], "severity": a["severity"], "message": a["message"]} for a in top]}


def template(f):
    lines = [f"RiskLens has live-scored {f['total_scored']} applications from {f['clients']} connected "
             f"client(s), with {f['open_alerts']} alert(s) currently open."]
    if f["auc"] is not None:
        lines.append(f"Live AUC is {f['auc']}, against a baseline of {f['baseline_auc']}.")
    lines.append(f"Approval ratio is {f['di_gender']} by gender and {f['di_age']} by age group; "
                 f"the current approval rate is {f['approval_rate']}%. Score drift (PSI) is {f['score_psi']}.")
    for a in f["top"]:
        lines.append(f"- {a['type']} ({a['severity']}): {a['message']}")
    return "\n".join(lines)


def grounding_check(text, facts):
    allowed = set()
    _collect(facts, allowed)
    for a in facts.get("top", []):
        allowed.update(round(float(x), 6) for x in NUMBER.findall(a["message"]))
    allowed |= {round(v * 100, 6) for v in list(allowed) if abs(v) <= 1.5}
    bad = []
    for tok in NUMBER.findall(text):
        dec = len(tok.split(".")[1]) if "." in tok else 0
        tol = 0.5 * 10 ** (-dec) + 1e-6
        if not any(abs(float(tok) - a) <= tol for a in allowed):
            bad.append(tok)
    return bad


def _llm(facts):
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        return None
    body = {"model": os.environ.get("RLAPI_LLM_MODEL", "claude-sonnet-5-5"), "max_tokens": 400,
            "messages": [{"role": "user", "content": "Write a 90-word live-ops summary of this AI model "
                          "monitoring snapshot for an on-call risk manager. Use ONLY numbers present in "
                          "the JSON.\n" + json.dumps(facts)}]}
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=json.dumps(body).encode(),
                                 method="POST", headers={"x-api-key": key, "anthropic-version": "2023-06-01",
                                                         "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.load(r)["content"][0]["text"]
    except Exception:
        return None


def generate(facts, llm_fn=None):
    txt = (llm_fn or _llm)(facts)
    if txt:
        bad = grounding_check(txt, facts)
        if not bad:
            return txt, "llm", []
        return template(facts), "template (LLM output rejected)", bad
    return template(facts), "template", []
