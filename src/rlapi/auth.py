"""API-key auth + a simple per-key sliding-window rate limiter (in-memory, thread-safe)."""
import secrets
import threading
import time

from fastapi import Header, HTTPException

from .config import RATE_LIMIT_PER_MIN

_LOCK = threading.Lock()
_HITS: dict[str, list[float]] = {}

# Pre-seeded demo keys so anyone can try the API immediately. In a real deployment
# these would be issued per client and stored hashed in a database.
API_KEYS = {
    "demo-key-alpha": "Bank Alpha",
    "demo-key-beta": "Bank Beta",
    "demo-admin": "Admin",
}


def new_api_key() -> str:
    return "rl-" + secrets.token_urlsafe(24)


def check_rate_limit(client_id: str):
    now = time.time()
    with _LOCK:
        hits = [t for t in _HITS.get(client_id, []) if now - t < 60]
        if len(hits) >= RATE_LIMIT_PER_MIN:
            raise HTTPException(status_code=429, detail="Rate limit exceeded: "
                                f"{RATE_LIMIT_PER_MIN} requests/minute per API key.")
        hits.append(now)
        _HITS[client_id] = hits


def require_api_key(x_api_key: str = Header(..., alias="X-API-Key")) -> str:
    if x_api_key not in API_KEYS:
        raise HTTPException(status_code=401, detail="Invalid API key. Use one of the demo keys "
                            "in the README, or provision your own via /v1/admin/clients.")
    check_rate_limit(x_api_key)
    return API_KEYS[x_api_key]
