from __future__ import annotations

import json
from pathlib import Path

DASHBOARD = Path(__file__).resolve().parents[1] / "dashboards" / "dc-env-monitor.json"


def test_grafana_dashboard_is_valid_and_references_project_metrics():
    data = json.loads(DASHBOARD.read_text())
    assert data["title"]
    assert data["uid"] == "dc-env-lab"
    exprs = []
    for panel in data["panels"]:
        for target in panel.get("targets", []):
            exprs.append(target.get("expr", ""))
    joined = "\n".join(exprs)
    for metric in (
        "dc_env_temperature_celsius",
        "dc_env_humidity_percent",
        "dc_env_alert_state",
        "dc_env_sensor_up",
        "dc_env_last_poll_success",
    ):
        assert metric in joined
