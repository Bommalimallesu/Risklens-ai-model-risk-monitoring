"""Concurrent multi-client live-traffic simulator.

Run the API first (another terminal):   uvicorn rlapi.main:app --reload
Then:                                     python traffic_sim.py --n 1500 --clients 4

Several simulated banks send applications concurrently (this is the "everyone can use it"
part: it is real HTTP traffic from independent clients hitting one shared, running service),
with scripted data/economic/fairness incidents woven through the stream, and a fraction of
earlier applications get their real outcome posted back later, the way labels actually arrive.
"""
import argparse
import asyncio
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

import httpx  # noqa: E402

from rlapi.datagen import generate_one  # noqa: E402

KEYS = ["demo-key-alpha", "demo-key-beta", "demo-admin"]


async def client_loop(base_url, api_key, n, total, offset, pending):
    async with httpx.AsyncClient(base_url=base_url, headers={"X-API-Key": api_key}, timeout=10) as hc:
        for i in range(n):
            record, will_default, stage = generate_one(offset + i, total, seed_offset=hash(api_key) % 1000)
            record.pop("_income_missing", None)
            try:
                r = await hc.post("/v1/applications", json=record)
                if r.status_code == 200:
                    aid = r.json()["application_id"]
                    pending.append((aid, will_default, api_key))
                else:
                    print(f"[{api_key}] score failed {r.status_code}: {r.text[:120]}")
            except httpx.HTTPError as e:
                print(f"[{api_key}] request error: {e}")
            if random.random() < 0.3 and len(pending) > 20:
                aid, outcome, k = pending.pop(random.randrange(len(pending)))
                try:
                    await hc.post(f"/v1/applications/{aid}/outcome", json={"defaulted": outcome},
                                  headers={"X-API-Key": k})
                except httpx.HTTPError:
                    pass
            await asyncio.sleep(random.uniform(0.0, 0.03))


async def main(base_url, n_per_client, n_clients):
    total = n_per_client * n_clients
    pending = []
    await asyncio.gather(*[
        client_loop(base_url, KEYS[c % len(KEYS)], n_per_client, total, c * n_per_client, pending)
        for c in range(n_clients)])
    async with httpx.AsyncClient(base_url=base_url, headers={"X-API-Key": "demo-admin"}) as hc:
        r = await hc.get("/v1/summary")
        print("\n--- Live executive summary ---")
        print(r.json().get("narrative", r.text))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:8000")
    ap.add_argument("--n", type=int, default=1500, help="applications per simulated client")
    ap.add_argument("--clients", type=int, default=4, help="number of concurrent simulated clients/banks")
    args = ap.parse_args()
    asyncio.run(main(args.url, args.n, args.clients))
