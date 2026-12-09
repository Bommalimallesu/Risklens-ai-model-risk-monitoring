"""Thread-safe live state: rolling window of scored applications + persistent SQLite audit trail.

Multiple API workers hitting this concurrently must never corrupt the rolling window or
double-count an alert, so every mutation goes through one lock.
"""
import sqlite3
import threading
import time
import uuid
from collections import deque

import pandas as pd

from .config import DB_PATH, OUTPUT_DIR, WINDOW_SIZE


class LiveStore:
    def __init__(self, window_size=WINDOW_SIZE, db_path=DB_PATH):
        self.window_size = window_size
        self.lock = threading.RLock()
        self.records = deque(maxlen=window_size)   # dicts: features + pred + approved + default + client_id + ts
        self.by_id = {}                              # application_id -> index info for outcome updates
        self.alerts = deque(maxlen=500)
        self.metrics_history = deque(maxlen=2000)
        self.clients_seen = {}
        self.total_scored = 0
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._init_db()

    def _init_db(self):
        with self.lock:
            self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS applications (
                application_id TEXT PRIMARY KEY, client_id TEXT, ts REAL,
                payload TEXT, pred REAL, approved INTEGER, outcome INTEGER);
            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, type TEXT, severity TEXT,
                value REAL, threshold REAL, message TEXT);
            CREATE TABLE IF NOT EXISTS metrics_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, n INTEGER, auc REAL, ece REAL,
                di_gender REAL, di_age REAL, score_psi REAL, approval_rate REAL);
            """)
            self.conn.commit()

    def add_application(self, client_id, record, pred, approved, application_id=None):
        application_id = application_id or str(uuid.uuid4())
        row = dict(record)
        row.update(application_id=application_id, client_id=client_id, ts=time.time(),
                   pred=pred, approved=approved, default=None)
        with self.lock:
            self.records.append(row)
            self.total_scored += 1
            self.clients_seen[client_id] = self.clients_seen.get(client_id, 0) + 1
            import json
            self.conn.execute(
                "INSERT INTO applications VALUES (?,?,?,?,?,?,?)",
                (application_id, client_id, row["ts"], json.dumps(record), pred, int(approved), None))
            self.conn.commit()
        return application_id

    def record_outcome(self, application_id, defaulted: bool) -> bool:
        with self.lock:
            found = False
            for r in self.records:
                if r["application_id"] == application_id:
                    r["default"] = int(defaulted)
                    found = True
                    break
            cur = self.conn.execute("UPDATE applications SET outcome=? WHERE application_id=?",
                                    (int(defaulted), application_id))
            self.conn.commit()
            return found or cur.rowcount > 0

    def window_df(self):
        with self.lock:
            if not self.records:
                return pd.DataFrame()
            return pd.DataFrame(list(self.records))

    def push_alerts(self, alerts):
        with self.lock:
            for a in alerts:
                a = dict(a, ts=time.time())
                self.alerts.append(a)
                self.conn.execute("INSERT INTO alerts (ts,type,severity,value,threshold,message) VALUES (?,?,?,?,?,?)",
                                  (a["ts"], a["type"], a["severity"], a["value"], a["threshold"], a["message"]))
            if alerts:
                self.conn.commit()

    def push_metrics(self, m):
        with self.lock:
            self.metrics_history.append(dict(m, ts=time.time()))
            self.conn.execute(
                "INSERT INTO metrics_log (ts,n,auc,ece,di_gender,di_age,score_psi,approval_rate) VALUES (?,?,?,?,?,?,?,?)",
                (time.time(), m["n"], m.get("auc"), m.get("ece"), m["di_gender"], m["di_age"],
                 m["score_psi"], m["approval_rate"]))
            self.conn.commit()

    def snapshot(self):
        with self.lock:
            return {"total_scored": self.total_scored, "clients": dict(self.clients_seen),
                    "recent_alerts": list(self.alerts)[-20:][::-1],
                    "latest_metrics": self.metrics_history[-1] if self.metrics_history else None}
