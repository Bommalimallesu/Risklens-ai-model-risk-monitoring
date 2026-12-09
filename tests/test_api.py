import time

import pytest
from fastapi.testclient import TestClient

from rlapi import main as rlapi_main
from rlapi.config import MIN_WINDOW_FOR_METRICS

PAYLOAD = dict(income=60000, credit_score=700, loan_amount=15000, employment_years=5,
               dti=0.3, num_delinquencies=0, region="North", loan_purpose="auto",
               gender="F", age_group="30-49")
H = {"X-API-Key": "demo-key-alpha"}


@pytest.fixture(autouse=True)
def _reset_rate_limiter():
    """The rate limiter's hit log is a module-level dict shared across the whole test
    session (it mirrors a real multi-request-over-time limiter), so each test needs a
    clean slate rather than inheriting another test's request count."""
    from rlapi.auth import _HITS
    _HITS.clear()
    yield
    _HITS.clear()


@pytest.fixture
def client():
    rlapi_main.MONITOR_INTERVAL_SECONDS = 0.05  # fast monitoring loop for tests
    with TestClient(rlapi_main.app) as c:
        yield c


def test_health(client):
    assert client.get("/v1/health").json()["status"] == "ok"


def test_missing_api_key_rejected(client):
    assert client.post("/v1/applications", json=PAYLOAD).status_code == 422
    assert client.post("/v1/applications", json=PAYLOAD, headers={"X-API-Key": "nope"}).status_code == 401


def test_invalid_application_is_rejected(client):
    bad = dict(PAYLOAD, credit_score=50)  # below the valid 300-900 range
    r = client.post("/v1/applications", json=bad, headers=H)
    assert r.status_code == 422


def test_score_and_outcome_roundtrip(client):
    r = client.post("/v1/applications", json=PAYLOAD, headers=H)
    assert r.status_code == 200
    body = r.json()
    assert 0 <= body["predicted_default_probability"] <= 1
    assert body["decision"] in ("approve", "deny")
    r2 = client.post(f"/v1/applications/{body['application_id']}/outcome",
                     json={"defaulted": False}, headers=H)
    assert r2.status_code == 200
    assert client.post("/v1/applications/not-a-real-id/outcome",
                       json={"defaulted": True}, headers=H).status_code == 404


def test_metrics_requires_warmup_then_available(client):
    assert client.get("/v1/metrics", headers=H).status_code == 409
    for _ in range(MIN_WINDOW_FOR_METRICS + 5):
        client.post("/v1/applications", json=PAYLOAD, headers=H)
    r = client.get("/v1/metrics", headers=H)
    assert r.status_code == 200
    assert 0 <= r.json()["di_gender"] <= 1


def test_fairness_incident_is_detected_live(client):
    """Send biased traffic (women systematically denied) and confirm the live monitor raises it."""
    for i in range(MIN_WINDOW_FOR_METRICS + 20):
        p = dict(PAYLOAD, gender="F" if i % 2 == 0 else "M",
                 credit_score=620 if i % 2 == 0 else 760)
        client.post("/v1/applications", json=p, headers=H)
    time.sleep(0.3)  # let the background monitor loop (0.05s interval) run at least once
    alerts = client.get("/v1/alerts", headers=H).json()
    assert any(a["type"] == "FAIRNESS" for a in alerts)


def test_rate_limit_eventually_blocks(client, monkeypatch):
    monkeypatch.setattr(rlapi_main, "require_api_key", rlapi_main.require_api_key)  # no-op, keeps import live
    from rlapi.config import RATE_LIMIT_PER_MIN
    from rlapi.auth import _HITS
    _HITS.clear()
    for _ in range(RATE_LIMIT_PER_MIN):
        client.post("/v1/applications", json=PAYLOAD, headers=H)
    r = client.post("/v1/applications", json=PAYLOAD, headers=H)
    assert r.status_code == 429


def test_summary_endpoint_after_traffic(client):
    for _ in range(MIN_WINDOW_FOR_METRICS + 5):
        client.post("/v1/applications", json=PAYLOAD, headers=H)
    r = client.get("/v1/summary", headers=H)
    assert r.status_code == 200
    assert "narrative" in r.json()


def test_kb_search(client):
    r = client.get("/v1/kb/search", params={"q": "approval ratio four-fifths"}, headers=H)
    assert r.status_code == 200 and any(x["type"] == "FAIRNESS" for x in r.json())


def test_websocket_streams_hello_and_metrics(client):
    with client.websocket_connect("/v1/ws") as ws:
        hello = ws.receive_json()
        assert hello["type"] == "hello"
        for i in range(MIN_WINDOW_FOR_METRICS + 5):
            r = client.post("/v1/applications", json=PAYLOAD, headers=H)
            assert r.status_code == 200, r.text  # fail fast instead of hanging on receive_json below
        msg = ws.receive_json()
        assert msg["type"] in ("metrics", "error")
