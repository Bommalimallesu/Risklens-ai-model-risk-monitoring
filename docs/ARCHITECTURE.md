# Architecture

## Why this is "real-time", not a replay
Earlier versions of this project (RiskLens, RiskLens Live) computed everything once, offline, over
a fixed dataset or a scripted set of windows. RiskLens API instead runs as a long-lived process:
state accumulates request by request, from real, concurrent HTTP callers, and the monitor loop
recomputes against whatever the rolling window currently holds — the same shape of system a bank
would actually deploy in front of a loan-origination pipeline.

## Concurrency and thread safety
Multiple requests can hit `/v1/applications` at once (Uvicorn can run multiple workers). All
mutable state lives in `LiveStore`, guarded by a single `threading.RLock`, so concurrent scoring
and the async monitor loop can never corrupt the rolling window or double-write an alert.

## Rolling-window monitoring vs the earlier fixed-window replay
Instead of 14 pre-built windows, `monitor.compute_metrics` runs over whatever the last
`WINDOW_SIZE` (default 500) scored applications are, recomputed every 2 seconds. Labelled
applications (where `/outcome` has been called) are used for AUC/ECE; all scored applications
(labelled or not) are used for drift and fairness, which is realistic: you know who was approved
immediately, but you only know who actually defaulted after time passes.

## Multi-tenancy
Every request carries an API key, mapped to a client name. Rate limiting is per key. The rolling
window is shared across all clients (one risk picture for the whole book), while
`/v1/summary`'s `clients` count and the SQLite `applications.client_id` column let you break
results out per client if needed.

## GenAI guardrail
Identical principle to the earlier projects: `narrative.grounding_check` rejects any number in
generated text that cannot be traced to the computed facts dict. This is checked on every call to
`/v1/summary`, not just once at report-build time, because facts change every 2 seconds here.

## What a real production version would add
- A real model registry and versioned, validated champion model instead of training on synthetic
  data at startup.
- Persistent rolling-window state (currently in-memory, lost on restart) via Redis or a database.
- Per-tenant isolated rolling windows and rate-limit tiers, plus real API-key issuance and hashing.
- TLS termination, horizontal scaling behind a load balancer, and a proper model-deployment
  pipeline (shadow mode, canary, rollback).
