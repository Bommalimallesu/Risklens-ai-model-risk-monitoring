
import json
import sqlite3
from datetime import datetime, timezone
from html import escape
from pathlib import Path

from .config import DB_PATH, OUTPUT_DIR


def generate_report():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(str(DB_PATH)) as conn:
        conn.row_factory = sqlite3.Row

        total = conn.execute(
            "SELECT COUNT(*) FROM applications"
        ).fetchone()[0]

        decisions = conn.execute("""
            SELECT
                SUM(CASE WHEN approved=1 THEN 1 ELSE 0 END) AS approved,
                SUM(CASE WHEN approved=0 THEN 1 ELSE 0 END) AS denied,
                SUM(CASE WHEN outcome IS NOT NULL THEN 1 ELSE 0 END) AS labelled
            FROM applications
        """).fetchone()

        metrics = conn.execute(
            "SELECT * FROM metrics_log ORDER BY id DESC LIMIT 1"
        ).fetchone()

        alerts = conn.execute(
            "SELECT * FROM alerts ORDER BY id DESC LIMIT 50"
        ).fetchall()

    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    report = {
        "project": "RiskLens",
        "report_type": "AI Model Risk and Compliance Report",
        "generated_at": generated,
        "applications": {
            "total": total,
            "approved": decisions["approved"] or 0,
            "denied": decisions["denied"] or 0,
            "labelled": decisions["labelled"] or 0
        },
        "latest_metrics": dict(metrics) if metrics else None,
        "recent_alerts": [dict(a) for a in alerts]
    }

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    json_path = OUTPUT_DIR / f"risklens_report_{timestamp}.json"
    html_path = OUTPUT_DIR / f"risklens_report_{timestamp}.html"

    json_path.write_text(json.dumps(report, indent=4, default=str), encoding="utf-8")

    def metric_rows():
        if not metrics:
            return "<tr><td colspan='2'>Metrics not available yet</td></tr>"
        return "".join(
            f"<tr><td>{escape(str(k))}</td><td>{escape(str(v))}</td></tr>"
            for k, v in dict(metrics).items()
        )

    alert_rows = "".join(
        f"<tr><td>{escape(str(a['type']))}</td>"
        f"<td>{escape(str(a['severity']))}</td>"
        f"<td>{escape(str(a['message']))}</td></tr>"
        for a in alerts
    ) or "<tr><td colspan='3'>No alerts recorded</td></tr>"

    html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<title>RiskLens Model Risk Report</title>
<style>
body {{font-family:Arial,sans-serif;background:#f4f6f8;color:#202938;margin:35px}}
main {{max-width:1000px;margin:auto;background:white;padding:35px;border-radius:12px}}
h1 {{color:#183b56}} h2 {{margin-top:30px;color:#245b78}}
.cards {{display:flex;gap:15px;flex-wrap:wrap}}
.card {{background:#edf3f7;padding:18px;border-radius:8px;flex:1;min-width:130px}}
.value {{font-size:27px;font-weight:bold;margin-top:8px}}
table {{width:100%;border-collapse:collapse;margin-top:15px}}
td,th {{padding:12px;border:1px solid #ddd;text-align:left}}
th {{background:#eaf0f4}}
small {{color:#667085}}
</style>
</head>
<body>
<main>
<h1>RiskLens</h1>
<h2>AI Model Risk & Compliance Report</h2>
<p><small>Generated: {escape(generated)}</small></p>
<h2>Application Overview</h2>
<div class="cards">
<div class="card">Total Applications<div class="value">{total}</div></div>
<div class="card">Approved<div class="value">{decisions['approved'] or 0}</div></div>
<div class="card">Denied<div class="value">{decisions['denied'] or 0}</div></div>
<div class="card">Labelled<div class="value">{decisions['labelled'] or 0}</div></div>
</div>
<h2>Latest Model Monitoring Metrics</h2>
<table><tr><th>Metric</th><th>Value</th></tr>{metric_rows()}</table>
<h2>Recent Risk Alerts</h2>
<table><tr><th>Type</th><th>Severity</th><th>Message</th></tr>
{alert_rows}</table>
<p><small>Generated from the RiskLens SQLite audit database.</small></p>
</main>
</body>
</html>"""

    html_path.write_text(html, encoding="utf-8")

    return {
        "status": "success",
        "json_report": str(json_path),
        "html_report": str(html_path),
        "applications": total
    }
