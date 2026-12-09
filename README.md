# RiskLens API
## Real-Time AI Model Risk & Compliance Monitoring Platform

**A multi-client AI risk control tower for real-time loan application scoring, model performance monitoring, fairness analysis, drift detection, and compliance reporting.**

<p align="center">

  ![Python](https://img.shields.io/badge/Python-3.11-blue)
  ![FastAPI](https://img.shields.io/badge/FastAPI-API-009688)
  ![Docker](https://img.shields.io/badge/Docker-Containerized-2496ED)
  ![SQLite](https://img.shields.io/badge/Database-SQLite-003B57)
  ![License](https://img.shields.io/badge/License-MIT-green)

</p>

---

## 1. Project Overview

RiskLens API is a continuously running AI model risk monitoring service designed to simulate how financial institutions can monitor automated loan decisions.

It accepts loan applications through REST APIs, generates risk predictions, records application activity, and continuously evaluates model behavior using a rolling monitoring window.

The platform brings together model performance monitoring, fairness analysis, data drift detection, API security, alerting, and audit reporting in one service.

Unlike a fixed-dataset demonstration, RiskLens API is designed to receive new application requests while its monitoring process continues running in the background.

### Core capabilities

- Real-time loan application risk scoring.
- Multiple API clients using individual API keys.
- Per-key rate limiting.
- Rolling-window model monitoring.
- Model performance and calibration measurement.
- Fairness and approval-ratio monitoring.
- Population Stability Index (PSI) drift detection.
- Threshold-based alert generation.
- Live WebSocket updates.
- Grounded AI-generated executive summaries.
- SQLite-based audit and monitoring records.
- HTML and JSON compliance report generation.

---

## 2. System Architecture


## System Architecture

```mermaid
flowchart TB

    subgraph CLIENT["1. CLIENT LAYER"]
        direction LR
        BANK_A["Bank Alpha"]
        BANK_B["Bank Beta"]
        BANK_C["Bank Gamma"]
    end

    subgraph SECURITY["2. SECURITY LAYER"]
        AUTH["API Key Authentication"]
        RATE["Rate Limiting"]
        AUTH --> RATE
    end

    subgraph APPLICATION["3. APPLICATION LAYER"]
        API["FastAPI Application"]
        INGEST["Loan Application Ingestion"]
        VALIDATE["Request Validation"]
        API --> INGEST --> VALIDATE
    end

    subgraph ML["4. MACHINE LEARNING LAYER"]
        MODEL["Champion ML Model"]
        PREDICT["Risk Prediction"]
        SCORE["Credit Risk Score"]
        DECISION["Risk Decision"]
        MODEL --> PREDICT --> SCORE --> DECISION
    end

    subgraph DATA["5. DATA LAYER"]
        STORE[("SQLite Audit Store")]
        WINDOW[("Rolling Application Window")]
    end

    subgraph MONITORING["6. MODEL MONITORING LAYER"]
        MONITOR["Background Monitoring Engine"]

        subgraph METRICS["MODEL PERFORMANCE METRICS"]
            AUC["AUC"]
            ECE["ECE"]
            PSI["Population Stability Index (PSI)"]
        end

        FAIR["Fairness Monitoring"]
        MONITOR --> AUC
        MONITOR --> ECE
        MONITOR --> PSI
        AUC --> FAIR
        ECE --> FAIR
        PSI --> FAIR
    end

    subgraph ALERTING["7. ALERTING AND COMMUNICATION LAYER"]
        ALERT["Alert Engine"]
        WS["WebSocket Updates"]
        ALERT --> WS
    end

    subgraph OUTPUT["8. OUTPUT AND REPORTING LAYER"]
        METRIC_OUT["Live Metrics"]
        SUMMARY["Risk Summary"]
        REPORT["HTML / JSON Reports"]
    end

    BANK_A --> AUTH
    BANK_B --> AUTH
    BANK_C --> AUTH

    RATE --> API
    VALIDATE --> MODEL
    DECISION --> STORE
    DECISION --> WINDOW

    WINDOW --> MONITOR
    FAIR --> ALERT

    STORE --> METRIC_OUT
    WS --> METRIC_OUT
    METRIC_OUT --> SUMMARY
    SUMMARY --> REPORT

    classDef client fill:#dbeafe,stroke:#2563eb,color:#1e3a8a,stroke-width:2px
    classDef security fill:#fef3c7,stroke:#d97706,color:#78350f,stroke-width:2px
    classDef application fill:#dcfce7,stroke:#16a34a,color:#14532d,stroke-width:2px
    classDef ml fill:#ffedd5,stroke:#ea580c,color:#7c2d12,stroke-width:2px
    classDef data fill:#e0e7ff,stroke:#4f46e5,color:#312e81,stroke-width:2px
    classDef monitoring fill:#f3e8ff,stroke:#9333ea,color:#581c87,stroke-width:2px
    classDef alerting fill:#fee2e2,stroke:#dc2626,color:#7f1d1d,stroke-width:2px
    classDef output fill:#ccfbf1,stroke:#0f766e,color:#134e4a,stroke-width:2px

    class BANK_A,BANK_B,BANK_C client
    class AUTH,RATE security
    class API,INGEST,VALIDATE application
    class MODEL,PREDICT,SCORE,DECISION ml
    class STORE,WINDOW data
    class MONITOR,AUC,ECE,PSI,FAIR monitoring
    class ALERT,WS alerting
    class METRIC_OUT,SUMMARY,REPORT output

    style CLIENT stroke:#2563eb,stroke-width:2px
    style SECURITY stroke:#d97706,stroke-width:2px
    style APPLICATION stroke:#16a34a,stroke-width:2px
    style ML stroke:#ea580c,stroke-width:2px
    style DATA stroke:#4f46e5,stroke-width:2px
    style MONITORING stroke:#9333ea,stroke-width:2px
    style ALERTING stroke:#dc2626,stroke-width:2px
    style OUTPUT stroke:#0f766e,stroke-width:2px
```


### Architecture components

| Component | Responsibility |
|---|---|
| FastAPI | REST API and request handling |
| Champion model | Loan application risk scoring |
| LiveStore | In-memory rolling state management |
| SQLite | Application, alert, and monitoring records |
| Background monitor | Periodic monitoring calculations |
| Alert engine | Threshold-based risk alerts |
| WebSocket | Live metrics and alert updates |
| Narrative engine | Grounded executive summaries |
| Report generator | HTML and JSON audit reports |
| Docker | Reproducible application deployment |

---

## 3. Real-Time Processing and Monitoring

RiskLens API operates as a long-running service. New application requests update the service's state, allowing monitoring to evaluate incoming traffic rather than relying exclusively on a predefined replay.

### Rolling-window monitoring

The monitoring engine evaluates the most recent scored applications in a configurable rolling window.

The default window size is 500 applications, with monitoring recalculated every two seconds.

| Metric | Purpose |
|---|---|
| AUC | Measures the model's ability to distinguish outcomes |
| ECE | Evaluates prediction calibration |
| PSI | Detects changes in input or score distributions |
| Fairness ratios | Compares approval outcomes across monitored groups |
| Approval rate | Tracks overall approval behavior |

**Outcome feedback loop:** Applications can receive their actual outcome later through the outcome API. This allows labelled records to contribute to performance and calibration calculations after their real outcomes become available.

---

## 4. Multi-Client API Design

The service supports multiple independent clients communicating with one running API instance.

Each request is authenticated using an API key supplied through the `X-API-Key` header.

Example demo clients:

- Bank Alpha
- Bank Beta
- Administrative client

The service applies rate limiting per API key and records client identifiers in its audit database.

**Concurrency note:** Shared in-memory state is protected using a thread lock within the application process. This implementation should not be treated as cross-process coordination for multiple Uvicorn workers.

---

## 5. AI Model Governance and Guardrails

RiskLens API combines model monitoring with basic governance controls.

### Model performance
- AUC monitoring.
- Calibration monitoring using ECE.
- Delayed outcome feedback.

### Fairness monitoring
- Gender-based approval ratio.
- Age-group approval ratio.
- Four-fifths rule monitoring.

### Drift monitoring
- PSI-based distribution monitoring.
- Rolling-window evaluation.
- Configurable risk thresholds.

### GenAI grounding control

The executive narrative component checks generated numerical statements against the computed facts available to the service.

If generated content contains unsupported numerical values, the grounding check rejects it and a fallback template is used.

This is intended to reduce unsupported numerical claims in AI-generated monitoring summaries.

---

## 6. API Endpoints

Interactive API documentation is available through FastAPI Swagger UI.

Base URL: `http://localhost:8000`

| Method | Endpoint | Description |
|---|---|---|
| GET | `/v1/health` | Service health check |
| POST | `/v1/applications` | Score a loan application |
| POST | `/v1/applications/{application_id}/outcome` | Submit an actual application outcome |
| GET | `/v1/metrics` | Retrieve monitoring metrics |
| GET | `/v1/alerts` | Retrieve generated alerts |
| GET | `/v1/summary` | Retrieve executive risk summary |
| POST | `/v1/reports/generate` | Generate HTML and JSON reports |
| GET | `/v1/kb/search?q=...` | Search the knowledge base |
| WS | `/v1/ws` | Receive live monitoring updates |

---

## 7. Technology Stack

| Category | Technologies |
|---|---|
| Programming language | Python |
| API framework | FastAPI |
| Data validation | Pydantic |
| Machine learning | Scikit-learn |
| Database | SQLite |
| Real-time communication | WebSocket |
| Concurrency | Async background tasks, threading locks |
| Monitoring | AUC, ECE, PSI, fairness ratios |
| AI governance | Grounding validation |
| Containerization | Docker, Docker Compose |
| Testing | Pytest |
| API documentation | OpenAPI / Swagger UI |

---

## 8. Installation and Execution

### Prerequisites

- Python 3.11 recommended
- Git
- Docker Desktop (optional)

### Option A: Run locally

Clone the repository:

```bash
git clone https://github.com/YOUR_USERNAME/YOUR_REPOSITORY.git
cd YOUR_REPOSITORY
```

Create a virtual environment:

```bash
python -m venv .venv
```

Activate it on Windows:

```powershell
.venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Start the API:

```bash
uvicorn rlapi.main:app --reload
```

Open the API documentation:

```text
http://localhost:8000/docs
```

### Option B: Run with Docker

```bash
docker compose up --build
```

The API will be available at:

```text
http://localhost:8000/docs
```

---

## 9. Generate Concurrent Demo Traffic

The project includes a traffic simulation script for generating application requests from multiple simulated clients.

```bash
python traffic_sim.py --n 600 --clients 4
```

This command is intended to simulate concurrent client traffic against the running API.

Review the API summary, metrics, and alerts after the simulation completes.

---

## 10. Example API Request

Submit a loan application:

```bash
curl -X POST http://localhost:8000/v1/applications \
  -H "X-API-Key: demo-key-alpha" \
  -H "Content-Type: application/json" \
  -d '{
    "income": 60000,
    "credit_score": 700,
    "loan_amount": 15000,
    "employment_years": 5,
    "dti": 0.3,
    "num_delinquencies": 0,
    "region": "North",
    "loan_purpose": "auto",
    "gender": "F",
    "age_group": "30-49"
  }'
```

Demo API keys are seeded for demonstration purposes:

```text
demo-key-alpha
demo-key-beta
demo-admin
```

**Important:** These are demonstration credentials, not production secrets.

---

## 11. Audit Report Generation

RiskLens API supports generating reports through the report-generation endpoint.

```http
POST /v1/reports/generate
```

The endpoint generates:

- JSON report containing structured monitoring information.
- HTML report for browser-based review.

Generated reports are stored in the project's `outputs` directory.

This provides a basic reporting workflow for reviewing model risk and monitoring results.

---

## 12. Testing

Run the automated test suite:

```bash
python -m pytest -q
```

The traffic simulator can also be used to exercise the API with concurrent requests.

Testing claims and benchmark results should be based on the latest actual test execution, not assumed from the existence of test files.

---

## 13. Project Structure

```text
risklens_api/
│
├── .github/
├── docs/
├── outputs/
│
├── src/
│   └── rlapi/
│       ├── __init__.py
│       ├── auth.py
│       ├── config.py
│       ├── datagen.py
│       ├── kb.py
│       ├── main.py
│       ├── model.py
│       ├── monitor.py
│       ├── narrative.py
│       ├── rag.py
│       ├── report_generator.py
│       ├── schemas.py
│       └── store.py
│
├── tests/
├── traffic_sim.py
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
├── pytest.ini
├── LICENSE
└── README.md
```

---

## 14. Engineering Skills Demonstrated

- Building REST APIs with FastAPI.
- Designing multi-client API authentication.
- Implementing machine learning scoring workflows.
- Monitoring model performance and calibration.
- Applying fairness and drift monitoring techniques.
- Building asynchronous monitoring workflows.
- Implementing WebSocket communication.
- Designing SQLite audit storage.
- Adding numerical grounding checks to GenAI output.
- Packaging services using Docker.
- Writing automated tests with Pytest.
- Generating structured audit reports.

---

## 15. Current Limitations and Production Roadmap

RiskLens API is an educational engineering prototype. It is not a certified banking platform or a regulated production risk system.

A production implementation would require additional engineering and governance controls.

| Current implementation | Production enhancement |
|---|---|
| Synthetic reference training data | Validated, versioned model registry |
| In-memory rolling window | Persistent distributed state |
| Single-process thread safety | Cross-process coordination |
| Shared monitoring window | Tenant-isolated monitoring |
| Demo API keys | Secure key issuance, hashing and rotation |
| Basic threshold alerts | Governed alert lifecycle |
| Local SQLite storage | Scalable managed database |
| Development deployment | TLS, load balancing and deployment controls |
| Basic model monitoring | Formal model validation and governance |

---

## 16. Project Objective

The objective of RiskLens API is to demonstrate how an AI-powered financial risk service can move beyond generating predictions and continuously monitor the behavior of its model.

It demonstrates the engineering concepts needed to connect model scoring, operational monitoring, fairness checks, drift detection, alerting, and audit reporting into one API-based application.

**Built as a practical AI model risk and compliance engineering project.**

---

## License

This project is licensed under the MIT License. See the `LICENSE` file for details.