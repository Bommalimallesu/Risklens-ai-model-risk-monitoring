
"""RiskLens API: real-time AI model scoring, monitoring, reporting and alerting.

Run:  uvicorn rlapi.main:app --reload
Docs: http://localhost:8000/docs
"""

import asyncio
import contextlib
import time

from fastapi import Depends, FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from . import monitor, narrative
from .auth import require_api_key
from .config import CUTOFF, MIN_WINDOW_FOR_METRICS, REF_N
from .datagen import generate
from .model import train_champion
from .rag import PolicyRetriever
from .report_generator import generate_report
from .schemas import AlertOut, ApplicationIn, MetricsOut, OutcomeIn, ScoreOut
from .store import LiveStore


MONITOR_INTERVAL_SECONDS = 2.0


class AppState:
    scorer = None
    ref_df = None
    baseline_auc = None
    store: LiveStore = None
    retriever: PolicyRetriever = None
    websockets: set = None
    latest_metrics: dict = None


state = AppState()


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    ref = generate(REF_N)
    state.scorer, state.ref_df, state.baseline_auc = train_champion(ref)
    state.store = LiveStore()
    state.retriever = PolicyRetriever()
    state.websockets = set()

    task = asyncio.create_task(_monitor_loop())

    yield

    task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await task


app = FastAPI(
    title="RiskLens API",
    version="1.1.0",
    lifespan=lifespan,
    description=(
        "Real-time AI model risk and compliance control tower: "
        "score applications, monitor drift, fairness and calibration, "
        "generate audit reports, and receive explained risk alerts."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


async def _monitor_loop():
    last_n = -1

    while True:
        await asyncio.sleep(MONITOR_INTERVAL_SECONDS)

        try:
            df = state.store.window_df()

            if len(df) < MIN_WINDOW_FOR_METRICS or len(df) == last_n:
                continue

            last_n = len(df)

            metrics = monitor.compute_metrics(
                df,
                state.ref_df,
                state.baseline_auc
            )

            state.store.push_metrics(metrics)

            alerts = monitor.evaluate_alerts(metrics)

            state.store.push_alerts(alerts)

            state.latest_metrics = metrics

            await _broadcast({
                "type": "metrics",
                "metrics": metrics,
                "new_alerts": alerts
            })

        except Exception as e:
            await _broadcast({
                "type": "error",
                "message": str(e)
            })


async def _broadcast(payload):
    dead = []

    for ws in list(state.websockets):
        try:
            await ws.send_json(payload)
        except Exception:
            dead.append(ws)

    for ws in dead:
        state.websockets.discard(ws)


@app.get("/v1/health")
def health():
    return {
        "status": "ok",
        "total_scored": state.store.total_scored if state.store else 0
    }


@app.post("/v1/applications", response_model=ScoreOut)
def score_application(
    app_in: ApplicationIn,
    client: str = Depends(require_api_key)
):
    record = app_in.model_dump(exclude={"application_id"})

    probability = state.scorer.predict_one(record)

    approved = probability < CUTOFF

    application_id = state.store.add_application(
        client,
        record,
        probability,
        approved,
        application_id=app_in.application_id
    )

    return ScoreOut(
        application_id=application_id,
        predicted_default_probability=round(probability, 4),
        decision="approve" if approved else "deny",
        cutoff=CUTOFF
    )


@app.post("/v1/applications/{application_id}/outcome")
def post_outcome(
    application_id: str,
    body: OutcomeIn,
    client: str = Depends(require_api_key)
):
    if not state.store.record_outcome(application_id, body.defaulted):
        raise HTTPException(404, "Unknown application_id")

    return {"status": "recorded"}


@app.get("/v1/metrics", response_model=MetricsOut)
def get_metrics(client: str = Depends(require_api_key)):
    df = state.store.window_df()

    if len(df) < MIN_WINDOW_FOR_METRICS:
        raise HTTPException(
            409,
            f"Need at least {MIN_WINDOW_FOR_METRICS} scored applications; "
            f"have {len(df)}. Send more traffic to /v1/applications."
        )

    metrics = (
        state.latest_metrics
        or monitor.compute_metrics(
            df,
            state.ref_df,
            state.baseline_auc
        )
    )

    return MetricsOut(
        n=metrics["n"],
        n_labeled=metrics["n_labeled"],
        auc=metrics["auc"],
        ece=metrics["ece"],
        baseline_auc=metrics["baseline_auc"],
        score_psi=metrics["score_psi"],
        max_feature=metrics["max_feature"],
        max_feature_psi=metrics["max_feature_psi"],
        missing_max=metrics["missing_max"],
        di_gender=metrics["di_gender"],
        di_age=metrics["di_age"],
        approval_rate=metrics["approval_rate"]
    )


@app.get("/v1/alerts", response_model=list[AlertOut])
def get_alerts(client: str = Depends(require_api_key)):
    return list(state.store.alerts)[::-1]


@app.get("/v1/summary")
def get_summary(client: str = Depends(require_api_key)):
    snapshot = state.store.snapshot()

    if not snapshot["latest_metrics"]:
        raise HTTPException(
            409,
            "Not enough traffic yet for a summary."
        )

    facts = narrative.build_facts(
        snapshot,
        snapshot["latest_metrics"]
    )

    text, source, _ = narrative.generate(facts)

    return {
        "narrative": text,
        "source": source,
        "facts": facts
    }


@app.post("/v1/reports/generate")
def create_report(client: str = Depends(require_api_key)):
    """Generate HTML and JSON model risk and compliance reports."""

    try:
        return generate_report()

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Report generation failed: {str(e)}"
        )


@app.get("/v1/kb/search")
def search_kb(
    q: str,
    client: str = Depends(require_api_key)
):
    return state.retriever.search(q, k=3)


@app.websocket("/v1/ws")
async def ws_monitor(ws: WebSocket):
    await ws.accept()
    state.websockets.add(ws)

    try:
        await ws.send_json({
            "type": "hello",
            "ts": time.time(),
            "total_scored": state.store.total_scored
        })

        while True:
            await ws.receive_text()

    except WebSocketDisconnect:
        pass

    finally:
        state.websockets.discard(ws)
